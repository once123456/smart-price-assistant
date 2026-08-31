from __future__ import annotations

from typing import Any, Iterable

from rerank.bucket_assigner import BucketAssigner
from rerank.normalizer import normalize_request

ARCHETYPE_RELEVANCE = {
    "exact_match": 3,
    "near_match": 2,
    "alternative": 1,
    "filtered_out": 0,
}

BUCKET_RELEVANCE = {
    "exact_match": 3,
    "near_match": 2,
    "alternative": 1,
    "filtered_out": 0,
}


def strip_internal_tags(record: dict[str, Any]) -> dict[str, Any]:
    out = dict(record)
    out.pop("_gen_query_variant", None)
    out.pop("_gen_meta", None)
    out["candidates"] = [dict(c) for c in out.get("candidates") or []]
    for cand in out["candidates"]:
        cand.pop("_gen_archetype", None)
        cand.pop("_gen_format", None)
    return out


def _meta_for_candidates(record: dict[str, Any]) -> dict[str, dict[str, Any]]:
    meta_list = record.get("_gen_meta") if isinstance(record.get("_gen_meta"), list) else []
    result: dict[str, dict[str, Any]] = {}
    for idx, cand in enumerate(record.get("candidates") or []):
        if not isinstance(cand, dict):
            continue
        cid = str(cand.get("candidate_id") or cand.get("id") or "")
        if not cid:
            continue
        meta = meta_list[idx] if idx < len(meta_list) and isinstance(meta_list[idx], dict) else {}
        if not meta and cand.get("_gen_archetype"):
            meta = {"archetype": cand.get("_gen_archetype")}
        result[cid] = meta
    return result


def _cap(value: int, maximum: int, reasons: list[str], reason: str) -> int:
    if value > maximum:
        reasons.append(reason)
        return maximum
    return value


def _force(value: int, target: int, reasons: list[str], reason: str) -> int:
    if reason not in reasons:
        reasons.append(reason)
    return target


def _adjust_relevance(
    base: int,
    signals: dict[str, Any],
    risk_flags: list[str],
    reasons: list[str],
) -> int:
    rel = base

    if "risk_category_conflict" in risk_flags or not signals.get("category_match"):
        return _force(rel, 0, reasons, "category_conflict_force_0")

    if "risk_condition_mismatch" in risk_flags or signals.get("condition_match") == "conflict":
        return _cap(rel, 1, reasons, "condition_conflict_cap_1")

    if signals.get("barcode_match") and not any(
        flag in risk_flags
        for flag in (
            "risk_category_conflict",
            "risk_model_conflict",
            "risk_storage_conflict",
            "risk_spec_conflict",
            "risk_condition_mismatch",
        )
    ):
        if rel < 3:
            reasons.append("barcode_match_floor_3")
        rel = max(rel, 3)

    if "risk_brand_conflict" in risk_flags and rel > 1:
        rel = _cap(rel, 1, reasons, "brand_conflict_cap_1")
    if "risk_model_conflict" in risk_flags and rel > 1:
        rel = _cap(rel, 1, reasons, "model_conflict_cap_1")
    if (
        "risk_storage_conflict" in risk_flags
        or "risk_spec_conflict" in risk_flags
        or signals.get("storage_match") == "diff"
        or signals.get("spec_conflict")
    ):
        rel = _cap(rel, 1, reasons, "core_spec_conflict_cap_1")

    if ("risk_color_mismatch" in risk_flags or signals.get("color_match") == "diff") and rel == 3:
        rel = _cap(rel, 2, reasons, "color_diff_exact_to_near")

    if not signals.get("has_structured_evidence"):
        rel = _cap(rel, 1, reasons, "no_structured_evidence_cap_1")

    if not any(reason.endswith("cap_1") or reason.endswith("force_0") for reason in reasons):
        reasons.append("no_core_conflict")
    return rel


def generate_synthetic_qrels(record: dict[str, Any]) -> list[dict[str, Any]]:
    clean = strip_internal_tags(record)
    normalized = normalize_request(clean)
    bucketing = BucketAssigner().assign_normalized(normalized.query, normalized.candidates)
    assignment_map = bucketing.assignment_map()
    meta_map = _meta_for_candidates(record)
    request_id = str(record.get("request_id") or "")
    query_id = normalized.query_id or normalized.query.query_id or ""

    qrels: list[dict[str, Any]] = []
    for candidate in normalized.candidates:
        assignment = assignment_map.get(candidate.candidate_id)
        if assignment is None:
            continue
        meta = meta_map.get(candidate.candidate_id) or {}
        archetype = meta.get("archetype")
        label_source = "synthetic_archetype_rules" if archetype else "synthetic_bucket_rules"
        if archetype in ARCHETYPE_RELEVANCE:
            base = ARCHETYPE_RELEVANCE[str(archetype)]
            reasons = [f"archetype:{archetype}"]
        else:
            base = BUCKET_RELEVANCE.get(assignment.bucket, 0)
            reasons = [f"bucket:{assignment.bucket}"]

        signals = assignment.signals or {}
        risk_flags = list(assignment.risk_flags or [])
        relevance = _adjust_relevance(base, signals, risk_flags, reasons)

        qrels.append(
            {
                "request_id": request_id,
                "query_id": query_id,
                "candidate_id": candidate.candidate_id,
                "relevance": relevance,
                "label_source": label_source,
                "label_reason": reasons,
                "bucket": assignment.bucket,
                "risk_flags": risk_flags,
            }
        )
    return qrels


def generate_qrels_for_records(records: Iterable[dict[str, Any]]) -> list[dict[str, Any]]:
    qrels: list[dict[str, Any]] = []
    for record in records:
        qrels.extend(generate_synthetic_qrels(record))
    return qrels
