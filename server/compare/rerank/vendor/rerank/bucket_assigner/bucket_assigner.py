from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Any

from rerank.bucket_assigner.models import (
    BUCKET_ALTERNATIVE,
    BUCKET_EXACT_MATCH,
    BUCKET_FILTERED_OUT,
    BUCKET_NEAR_MATCH,
    NEW_CONDITIONS,
    USED_CONDITIONS,
    BucketAssignment,
    BucketConfig,
    BucketingResult,
    QueryContext,
)
from rerank.normalizer.models import NormalizedCandidate, NormalizedQuery

SPEC_KEYS = (
    "spec",
    "storage",
    "storage_gb",
    "storage_norm",
    "storage_display",
    "color",
    "color_norm",
    "version",
    "version_norm",
    "volume_ml",
    "condition",
    "condition_norm",
)

BARCODE_KEYS = ("gtin", "ean", "upc", "barcode", "mpn", "isbn")
CORE_SPEC_KEYS = ("storage", "storage_gb", "storage_norm", "storage_display", "spec")
COLOR_KEYS = ("color", "color_norm")
VERSION_KEYS = ("version", "version_norm")
CONDITION_KEYS = ("condition", "condition_norm")


@dataclass
class MatchSignals:
    category_match: bool = False
    brand_match: str = "none"  # exact | partial | none
    model_match: str = "none"
    barcode_match: bool = False
    storage_match: str = "unknown"  # exact | missing | conflict | unknown
    color_match: str = "unknown"  # exact | missing_query | diff | unknown
    version_match: str = "unknown"  # exact | diff | missing | unknown
    condition_match: str = "unknown"  # exact | missing | conflict | unknown
    spec_overlap: float = 0.0
    spec_conflict: bool = False
    image_sim: float | None = None
    text_similar: float = 0.0
    has_structured_evidence: bool = False
    query_has_model: bool = False
    query_has_color: bool = False

    def to_dict(self) -> dict[str, Any]:
        return {
            "category_match": self.category_match,
            "brand_match": self.brand_match,
            "model_match": self.model_match,
            "barcode_match": self.barcode_match,
            "storage_match": self.storage_match,
            "color_match": self.color_match,
            "version_match": self.version_match,
            "condition_match": self.condition_match,
            "spec_overlap": round(self.spec_overlap, 4),
            "spec_conflict": self.spec_conflict,
            "image_sim": self.image_sim,
            "text_similar": round(self.text_similar, 4),
            "has_structured_evidence": self.has_structured_evidence,
            "query_has_model": self.query_has_model,
            "query_has_color": self.query_has_color,
        }


def _normalize_text(text: str | None) -> str:
    if not text:
        return ""
    text = text.strip().lower()
    return re.sub(r"[\s\-_/|,，]+", " ", text)


def _token_set(text: str | None) -> set[str]:
    normalized = _normalize_text(text)
    return {t for t in normalized.split() if t} if normalized else set()


def _token_overlap_ratio(a: str | None, b: str | None) -> float:
    ta, tb = _token_set(a), _token_set(b)
    if not ta or not tb:
        return 0.0
    return len(ta & tb) / len(ta | tb)


def _first_attr(source: dict[str, Any], keys: tuple[str, ...]) -> str | None:
    for key in keys:
        val = source.get(key)
        if val not in (None, ""):
            return _normalize_text(str(val))
    return None


def _extract_spec_map(source: dict[str, Any]) -> dict[str, str]:
    specs: dict[str, str] = {}
    for key in SPEC_KEYS:
        value = source.get(key)
        if value not in (None, ""):
            specs[key] = _normalize_text(str(value))
    return specs


def _extract_barcode(source: dict[str, Any]) -> str | None:
    for key in BARCODE_KEYS:
        value = source.get(key)
        if value not in (None, ""):
            return _normalize_text(str(value))
    return None


def _field_triplet(
    query_attrs: dict[str, Any],
    cand_attrs: dict[str, Any],
    keys: tuple[str, ...],
) -> str:
    """exact | missing_query | diff | unknown"""
    qv = _first_attr(query_attrs, keys)
    cv = _first_attr(cand_attrs, keys)
    if not qv:
        return "missing_query"
    if not cv:
        return "unknown"
    if qv == cv:
        return "exact"
    return "diff"


def _condition_norm(value: str | None) -> str | None:
    if not value:
        return None
    v = value.lower()
    if v in NEW_CONDITIONS or "new" in v:
        return "new"
    if v in USED_CONDITIONS or v in {"refurbished", "used"}:
        return "used"
    return v


def build_query_context(query: dict[str, Any]) -> QueryContext:
    structured = query.get("structured_attrs") or {}
    if not isinstance(structured, dict):
        structured = {}
    return QueryContext(
        query_id=query.get("query_id"),
        ocr_text=query.get("ocr_text"),
        query_category=query.get("query_category") or structured.get("category"),
        internal_category_id=structured.get("internal_category_id"),
        brand=structured.get("brand"),
        model=structured.get("model"),
        attrs=dict(structured),
        gtin=_extract_barcode(structured) or _extract_barcode(query),
        mpn=structured.get("mpn") or query.get("mpn"),
    )


def build_query_context_from_normalized(query: NormalizedQuery) -> QueryContext:
    attrs = dict(query.attrs)
    if query.brand:
        attrs.setdefault("brand", query.brand)
    if query.model:
        attrs.setdefault("model", query.model)
    return QueryContext(
        query_id=query.query_id,
        ocr_text=query.ocr_text_clean or query.ocr_text,
        query_category=query.query_category or query.platform_category,
        internal_category_id=query.internal_category_id,
        brand=query.brand,
        model=query.model,
        attrs=attrs,
        gtin=query.barcode or _extract_barcode(attrs),
        mpn=attrs.get("mpn"),
    )


def _group_assignments(assignments: list[BucketAssignment]) -> dict[str, list[BucketAssignment]]:
    grouped = {
        BUCKET_EXACT_MATCH: [],
        BUCKET_NEAR_MATCH: [],
        BUCKET_ALTERNATIVE: [],
        BUCKET_FILTERED_OUT: [],
    }
    for item in assignments:
        grouped.setdefault(item.bucket, []).append(item)
    return grouped


class BucketAssigner:
    """V0 候选语义分桶：仅判别 exact / near / alternative / filtered_out，不计算最终分数。"""

    def __init__(self, config: BucketConfig | None = None) -> None:
        self.config = config or BucketConfig()

    def _category_match(self, query: QueryContext, candidate: NormalizedCandidate) -> bool:
        if query.internal_category_id and candidate.internal_category_id:
            return query.internal_category_id == candidate.internal_category_id
        if query.query_category and candidate.internal_category:
            return _normalize_text(query.query_category) == _normalize_text(candidate.internal_category)
        return False

    @staticmethod
    def _brand_match(query_brand: str | None, candidate_brand: str | None) -> str:
        qb, cb = _normalize_text(query_brand), _normalize_text(candidate_brand)
        if not qb or not cb:
            return "none"
        if qb == cb:
            return "exact"
        if qb in cb or cb in qb or _token_overlap_ratio(qb, cb) >= 0.5:
            return "partial"
        return "none"

    @staticmethod
    def _model_match(query_model: str | None, candidate_model: str | None) -> str:
        qm, cm = _normalize_text(query_model), _normalize_text(candidate_model)
        if not qm or not cm:
            return "none"
        if qm == cm:
            return "exact"
        if qm in cm or cm in qm:
            return "partial"
        if _token_overlap_ratio(qm, cm) >= 0.5:
            return "partial"
        return "none"

    def _barcode_match(self, query: QueryContext, candidate: NormalizedCandidate) -> bool:
        codes = {c for c in (_normalize_text(query.gtin), _normalize_text(query.mpn)) if c}
        if not codes:
            return False
        cand = _extract_barcode(candidate.attrs)
        return bool(cand and cand in codes)

    @staticmethod
    def _spec_compare(query: QueryContext, candidate: NormalizedCandidate) -> tuple[float, bool]:
        q_specs = _extract_spec_map(query.attrs)
        c_specs = _extract_spec_map(candidate.attrs)
        comparable = [k for k in q_specs if k in c_specs]
        if not comparable:
            return 0.0, False
        matched = sum(1 for k in comparable if q_specs[k] == c_specs[k])
        conflict = any(q_specs[k] != c_specs[k] for k in comparable)
        return matched / len(comparable), conflict

    def _compute_signals(
        self,
        query: QueryContext,
        candidate: NormalizedCandidate,
    ) -> MatchSignals:
        cfg = self.config
        cand_text = " ".join(filter(None, [candidate.title_clean or candidate.title, candidate.model, candidate.brand]))
        signals = MatchSignals(
            category_match=self._category_match(query, candidate),
            brand_match=self._brand_match(query.brand, candidate.brand),
            model_match=self._model_match(query.model, candidate.model),
            barcode_match=self._barcode_match(query, candidate),
            storage_match=_field_triplet(query.attrs, candidate.attrs, CORE_SPEC_KEYS),
            color_match=_field_triplet(query.attrs, candidate.attrs, COLOR_KEYS),
            version_match=_field_triplet(query.attrs, candidate.attrs, VERSION_KEYS),
            image_sim=candidate.image_similarity,
            text_similar=_token_overlap_ratio(query.ocr_text, cand_text),
        )
        q_cond = _condition_norm(_first_attr(query.attrs, CONDITION_KEYS))
        c_cond = _condition_norm(_first_attr(candidate.attrs, CONDITION_KEYS))
        if not q_cond:
            signals.condition_match = "missing_query"
        elif not c_cond:
            signals.condition_match = "unknown"
        elif q_cond == c_cond:
            signals.condition_match = "exact"
        elif q_cond == "new" and c_cond == "used":
            signals.condition_match = "conflict"
        else:
            signals.condition_match = "diff"

        signals.spec_overlap, signals.spec_conflict = self._spec_compare(query, candidate)
        signals.query_has_model = bool(_normalize_text(query.model))
        signals.query_has_color = bool(_first_attr(query.attrs, COLOR_KEYS))
        signals.has_structured_evidence = (
            signals.brand_match != "none"
            or signals.model_match != "none"
            or signals.barcode_match
            or signals.text_similar >= cfg.min_evidence_text_similar
            or float(signals.image_sim or 0.0) >= cfg.min_evidence_image_sim
        )
        return signals

    def _collect_risks(self, signals: MatchSignals) -> list[str]:
        risks: list[str] = []
        if not signals.category_match:
            risks.append("risk_category_conflict")
        if signals.brand_match == "none" and not signals.barcode_match:
            risks.append("risk_brand_conflict")
        if (
            signals.model_match == "none"
            and signals.brand_match != "none"
            and not signals.barcode_match
        ):
            risks.append("risk_model_conflict")
        if signals.storage_match == "diff":
            risks.append("risk_storage_conflict")
        if signals.color_match == "diff":
            risks.append("risk_color_mismatch")
        if signals.version_match == "diff":
            risks.append("risk_version_mismatch")
        if signals.condition_match == "conflict":
            risks.append("risk_condition_mismatch")
        if signals.spec_conflict:
            risks.append("risk_spec_conflict")
        if not signals.has_structured_evidence:
            risks.append("risk_no_match_evidence")
        img = float(signals.image_sim or 0.0)
        if img > 0 and img < self.config.near_match_min_image_sim:
            risks.append("risk_low_image_similarity")
        return risks

    def _try_filtered_out(self, signals: MatchSignals) -> tuple[bool, list[str], list[str]]:
        cfg = self.config
        reasons: list[str] = []
        risks = self._collect_risks(signals)

        if not signals.category_match:
            return True, ["category_conflict"], risks

        if signals.condition_match == "conflict":
            return True, ["condition_conflict"], risks

        if (
            signals.brand_match == "none"
            and not signals.barcode_match
            and signals.text_similar < cfg.min_evidence_text_similar
            and float(signals.image_sim or 0.0) < cfg.min_evidence_image_sim
        ):
            return True, ["brand_conflict_no_evidence"], risks

        if (
            signals.query_has_model
            and signals.model_match == "none"
            and signals.brand_match == "exact"
            and not signals.barcode_match
        ):
            return True, ["model_conflict"], risks

        if not signals.has_structured_evidence:
            return True, ["no_match_evidence"], risks

        return False, reasons, risks

    def _try_exact_match(self, signals: MatchSignals) -> tuple[bool, list[str]]:
        if not signals.category_match:
            return False, []
        if signals.brand_match != "exact" and not signals.barcode_match:
            return False, []
        identity_ok = signals.model_match == "exact" or signals.barcode_match
        if not identity_ok:
            return False, []
        if signals.storage_match == "diff":
            return False, []
        if signals.color_match == "diff":
            return False, []
        if signals.condition_match == "conflict":
            return False, []
        if signals.spec_conflict:
            return False, []

        reasons = ["category_match", "brand_match"]
        if signals.barcode_match:
            reasons.append("barcode_match")
        else:
            reasons.append("model_match")
        if signals.storage_match == "exact":
            reasons.append("storage_match")
        elif signals.storage_match == "missing_query":
            reasons.append("storage_unspecified")
        if signals.color_match in {"exact", "missing_query"}:
            reasons.append("color_match" if signals.color_match == "exact" else "color_unspecified")
        if signals.condition_match == "exact":
            reasons.append("condition_match")
        return True, reasons

    def _try_near_match(self, signals: MatchSignals) -> tuple[bool, list[str]]:
        if not signals.category_match:
            return False, []
        if signals.brand_match != "exact":
            return False, []
        if signals.model_match not in {"exact", "partial"} and not signals.barcode_match:
            return False, []
        if signals.condition_match == "conflict":
            return False, []

        non_core_diffs = 0
        if signals.color_match == "diff":
            non_core_diffs += 1
        if signals.version_match == "diff":
            non_core_diffs += 1
        if signals.storage_match == "diff":
            return False, []
        if non_core_diffs == 0 and signals.model_match == "exact" and not signals.spec_conflict:
            return False, []

        reasons = ["category_match", "brand_match"]
        if signals.model_match == "partial":
            reasons.append("model_near_match")
        else:
            reasons.append("model_match")
        if signals.color_match == "diff":
            reasons.append("color_diff")
        if signals.version_match == "diff":
            reasons.append("version_diff")
        if signals.storage_match == "exact":
            reasons.append("storage_match")
        return True, reasons

    def _try_alternative(self, signals: MatchSignals) -> tuple[bool, list[str]]:
        cfg = self.config
        if not signals.category_match:
            return False, []

        brand_diff = signals.brand_match in {"none", "partial"}
        model_diff = signals.model_match in {"none", "partial"} or (
            signals.brand_match == "exact" and signals.model_match == "none"
        )
        if not brand_diff and not model_diff:
            return False, []

        has_similarity = (
            signals.text_similar >= cfg.alternative_min_text_similar
            or float(signals.image_sim or 0.0) >= cfg.alternative_min_image_sim
            or signals.brand_match == "partial"
        )
        if not has_similarity:
            return False, []

        reasons = ["category_match", "alternative_product"]
        if brand_diff:
            reasons.append("brand_diff")
        if model_diff:
            reasons.append("model_diff")
        if signals.text_similar >= cfg.alternative_min_text_similar:
            reasons.append("text_similar")
        return True, reasons

    def _assign_bucket(self, signals: MatchSignals) -> tuple[str, list[str], list[str]]:
        risks = self._collect_risks(signals)

        filtered, f_reasons, f_risks = self._try_filtered_out(signals)
        if filtered:
            return BUCKET_FILTERED_OUT, f_reasons, f_risks

        ok, reasons = self._try_exact_match(signals)
        if ok:
            return BUCKET_EXACT_MATCH, reasons, risks

        ok, reasons = self._try_near_match(signals)
        if ok:
            return BUCKET_NEAR_MATCH, reasons, risks

        ok, reasons = self._try_alternative(signals)
        if ok:
            return BUCKET_ALTERNATIVE, reasons, risks

        return BUCKET_FILTERED_OUT, ["insufficient_match_evidence"], risks

    def assign_one(
        self,
        query: QueryContext,
        candidate: NormalizedCandidate,
    ) -> BucketAssignment:
        signals = self._compute_signals(query, candidate)
        bucket, reasons, risks = self._assign_bucket(signals)
        return BucketAssignment(
            candidate_id=candidate.candidate_id,
            bucket=bucket,
            bucket_reason=reasons,
            risk_flags=risks,
            signals=signals.to_dict(),
        )

    def assign_many(
        self,
        query: QueryContext,
        candidates: list[NormalizedCandidate],
    ) -> list[BucketAssignment]:
        return [self.assign_one(query, c) for c in candidates]

    def assign_normalized(
        self,
        query: NormalizedQuery,
        candidates: list[NormalizedCandidate],
    ) -> BucketingResult:
        ctx = build_query_context_from_normalized(query)
        assignments = self.assign_many(ctx, candidates)
        return BucketingResult(
            query_id=ctx.query_id,
            assignments=assignments,
            buckets=_group_assignments(assignments),
        )

    def assign_request(
        self,
        query: dict[str, Any],
        candidates: list[NormalizedCandidate],
    ) -> BucketingResult:
        ctx = build_query_context(query)
        assignments = self.assign_many(ctx, candidates)
        return BucketingResult(
            query_id=ctx.query_id,
            assignments=assignments,
            buckets=_group_assignments(assignments),
        )
