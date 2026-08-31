from __future__ import annotations

from collections import Counter
from typing import Any, Iterable

from rerank.rerank_service import rerank_dict


def _iter_warning_codes(response: dict[str, Any]) -> Iterable[str]:
    blocks = response.get("blocks") if isinstance(response.get("blocks"), dict) else {}
    for warning in blocks.get("warnings") or []:
        if isinstance(warning, dict) and warning.get("code"):
            yield str(warning["code"])


def _iter_debug_traces(response: dict[str, Any]) -> Iterable[dict[str, Any]]:
    debug = response.get("debug_info") if isinstance(response.get("debug_info"), dict) else {}
    traces = debug.get("candidate_traces") if isinstance(debug, dict) else None
    if not isinstance(traces, list):
        return
    for trace in traces:
        if isinstance(trace, dict):
            yield trace


def evaluate_requests(
    requests: Iterable[dict[str, Any]],
    *,
    debug: bool = True,
) -> dict[str, Any]:
    status_counts: Counter[str] = Counter()
    warning_counts: Counter[str] = Counter()
    bucket_counts: Counter[str] = Counter()

    request_count = 0
    candidate_count_in = 0
    candidate_count_out = 0
    exact_cluster_count = 0
    has_exact_count = 0
    filtered_trace_count = 0
    trace_count = 0
    reranked_trace_count = 0

    for request in requests:
        request_count += 1
        req = dict(request)
        controls = dict(req.get("controls") or {})
        controls["debug"] = debug
        req["controls"] = controls

        response = rerank_dict(req)
        meta = response.get("meta") or {}
        summary = response.get("summary") or {}
        blocks = response.get("blocks") or {}

        status_counts[str(meta.get("status") or "unknown")] += 1
        candidate_count_in += int(meta.get("candidate_count_in") or 0)
        candidate_count_out += int(meta.get("candidate_count_out") or 0)
        if summary.get("has_exact_match"):
            has_exact_count += 1
        if blocks.get("exact_match_cluster") is not None:
            exact_cluster_count += 1
        warning_counts.update(_iter_warning_codes(response))

        for trace in _iter_debug_traces(response):
            trace_count += 1
            bucket_counts[str(trace.get("bucket") or "unknown")] += 1
            if trace.get("filtered"):
                filtered_trace_count += 1
            before = trace.get("rank_before_constraints")
            after = trace.get("rank_after_constraints")
            if before is not None and after is not None and before != after:
                reranked_trace_count += 1

    avg_in = candidate_count_in / request_count if request_count else 0.0
    avg_out = candidate_count_out / request_count if request_count else 0.0
    return {
        "request_count": request_count,
        "candidate_count_in": candidate_count_in,
        "candidate_count_out": candidate_count_out,
        "avg_candidate_count_in": round(avg_in, 4),
        "avg_candidate_count_out": round(avg_out, 4),
        "status_counts": dict(status_counts),
        "warning_counts": dict(warning_counts),
        "bucket_counts": dict(bucket_counts),
        "has_exact_match_rate": round(has_exact_count / request_count, 4)
        if request_count
        else 0.0,
        "exact_match_cluster_rate": round(exact_cluster_count / request_count, 4)
        if request_count
        else 0.0,
        "filtered_trace_count": filtered_trace_count,
        "trace_count": trace_count,
        "filtered_trace_rate": round(filtered_trace_count / trace_count, 4)
        if trace_count
        else 0.0,
        "reranked_trace_count": reranked_trace_count,
    }
