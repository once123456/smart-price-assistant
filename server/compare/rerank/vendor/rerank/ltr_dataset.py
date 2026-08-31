from __future__ import annotations

import json
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any, Iterable


EXCLUDE_FEATURES = {
    "request_id",
    "query_id",
    "candidate_id",
    "title",
    "filtered",
    "rank_before_constraints",
    "rank_after_constraints",
}


@dataclass
class FeatureSpec:
    numeric_features: list[str] = field(default_factory=list)
    categorical_features: dict[str, list[str]] = field(default_factory=dict)
    multi_value_features: dict[str, list[str]] = field(default_factory=dict)
    feature_names: list[str] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "FeatureSpec":
        return cls(
            numeric_features=list(data.get("numeric_features") or []),
            categorical_features={
                str(k): [str(v) for v in vals]
                for k, vals in (data.get("categorical_features") or {}).items()
            },
            multi_value_features={
                str(k): [str(v) for v in vals]
                for k, vals in (data.get("multi_value_features") or {}).items()
            },
            feature_names=list(data.get("feature_names") or []),
        )


@dataclass
class LTRDataset:
    x: list[list[float]]
    y: list[int]
    group: list[int]
    query_ids: list[str]
    candidate_ids: list[str]
    feature_spec: FeatureSpec


def load_jsonl(path: Path | str) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    with Path(path).open(encoding="utf-8") as fin:
        for line in fin:
            line = line.strip()
            if line:
                rows.append(json.loads(line))
    return rows


def load_feature_spec(path: Path | str) -> FeatureSpec:
    return FeatureSpec.from_dict(json.loads(Path(path).read_text(encoding="utf-8")))


def save_feature_spec(spec: FeatureSpec, path: Path | str) -> None:
    target = Path(path)
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(
        json.dumps(spec.to_dict(), ensure_ascii=False, indent=2),
        encoding="utf-8",
    )


def qrels_to_label_map(qrels: Iterable[dict[str, Any]]) -> dict[tuple[str, str], int]:
    labels: dict[tuple[str, str], int] = {}
    for row in qrels:
        query_id = str(row.get("query_id") or "")
        candidate_id = str(row.get("candidate_id") or "")
        if not query_id or not candidate_id:
            continue
        labels[(query_id, candidate_id)] = int(row.get("relevance") or 0)
    return labels


def _is_number(value: Any) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool)


def _as_list(value: Any) -> list[str]:
    if isinstance(value, list):
        return [str(v) for v in value if v not in (None, "")]
    return []


def _is_categorical_scalar(value: Any) -> bool:
    return isinstance(value, str) or isinstance(value, bool) or value is None


def build_feature_spec(rows: Iterable[dict[str, Any]]) -> FeatureSpec:
    numeric: set[str] = set()
    categorical: dict[str, set[str]] = {}
    multi_value: dict[str, set[str]] = {}

    for row in rows:
        for key, value in row.items():
            if key in EXCLUDE_FEATURES:
                continue
            if _is_number(value):
                numeric.add(key)
            elif isinstance(value, bool):
                categorical.setdefault(key, set()).add(str(value).lower())
            elif isinstance(value, str) or value is None:
                categorical.setdefault(key, set()).add(str(value or ""))
            elif isinstance(value, list):
                values = _as_list(value)
                if values:
                    multi_value.setdefault(key, set()).update(values)

    numeric_features = sorted(numeric)
    categorical_features = {k: sorted(v) for k, v in sorted(categorical.items())}
    multi_value_features = {k: sorted(v) for k, v in sorted(multi_value.items())}

    feature_names: list[str] = []
    feature_names.extend(numeric_features)
    for key, values in categorical_features.items():
        feature_names.extend([f"{key}={value}" for value in values])
    for key, values in multi_value_features.items():
        feature_names.extend([f"{key}~{value}" for value in values])

    return FeatureSpec(
        numeric_features=numeric_features,
        categorical_features=categorical_features,
        multi_value_features=multi_value_features,
        feature_names=feature_names,
    )


def encode_feature_row(row: dict[str, Any], spec: FeatureSpec) -> list[float]:
    features: list[float] = []
    for key in spec.numeric_features:
        value = row.get(key)
        features.append(float(value) if _is_number(value) else 0.0)

    for key, values in spec.categorical_features.items():
        raw = row.get(key)
        value = str(raw).lower() if isinstance(raw, bool) else str(raw or "")
        features.extend(1.0 if value == option else 0.0 for option in values)

    for key, values in spec.multi_value_features.items():
        present = set(_as_list(row.get(key)))
        features.extend(1.0 if option in present else 0.0 for option in values)
    return features


def build_ltr_dataset(
    feature_rows: Iterable[dict[str, Any]],
    qrels: Iterable[dict[str, Any]],
    *,
    feature_spec: FeatureSpec | None = None,
) -> LTRDataset:
    labels = qrels_to_label_map(qrels)
    joined: list[tuple[str, str, int, dict[str, Any]]] = []
    for row in feature_rows:
        query_id = str(row.get("query_id") or "")
        candidate_id = str(row.get("candidate_id") or "")
        if not query_id or not candidate_id:
            continue
        label = labels.get((query_id, candidate_id))
        if label is None:
            continue
        joined.append((query_id, candidate_id, label, row))

    joined.sort(key=lambda x: (x[0], x[1]))
    rows = [row for _, _, _, row in joined]
    spec = feature_spec or build_feature_spec(rows)

    x = [encode_feature_row(row, spec) for row in rows]
    y = [label for _, _, label, _ in joined]
    candidate_ids = [candidate_id for _, candidate_id, _, _ in joined]

    group: list[int] = []
    query_ids: list[str] = []
    current_query: str | None = None
    count = 0
    for query_id, _, _, _ in joined:
        if current_query is None:
            current_query = query_id
        if query_id != current_query:
            query_ids.append(current_query)
            group.append(count)
            current_query = query_id
            count = 0
        count += 1
    if current_query is not None:
        query_ids.append(current_query)
        group.append(count)

    return LTRDataset(
        x=x,
        y=y,
        group=group,
        query_ids=query_ids,
        candidate_ids=candidate_ids,
        feature_spec=spec,
    )


def train_valid_split_by_query(
    dataset: LTRDataset,
    valid_ratio: float = 0.2,
) -> tuple[LTRDataset, LTRDataset]:
    query_count = len(dataset.group)
    if query_count < 2 or valid_ratio <= 0:
        return dataset, LTRDataset([], [], [], [], [], dataset.feature_spec)

    valid_queries = max(1, int(round(query_count * valid_ratio)))
    train_queries = max(1, query_count - valid_queries)

    def slice_by_query(start_q: int, end_q: int) -> LTRDataset:
        row_start = sum(dataset.group[:start_q])
        row_end = sum(dataset.group[:end_q])
        return LTRDataset(
            x=dataset.x[row_start:row_end],
            y=dataset.y[row_start:row_end],
            group=dataset.group[start_q:end_q],
            query_ids=dataset.query_ids[start_q:end_q],
            candidate_ids=dataset.candidate_ids[row_start:row_end],
            feature_spec=dataset.feature_spec,
        )

    return slice_by_query(0, train_queries), slice_by_query(train_queries, query_count)
