from __future__ import annotations

from typing import Any, Iterable

from rerank.rerank_service import RerankService, RerankServiceRun


def _flatten(prefix: str, value: dict[str, Any]) -> dict[str, Any]:
    return {f"{prefix}.{k}": v for k, v in value.items()}


class FeatureExporter:
    """Candidate-level feature exporter for V0 rule baseline and ML training."""

    def export_run(self, run: RerankServiceRun) -> list[dict[str, Any]]:
        kept_rank = {
            item.candidate_id: rank
            for rank, item in enumerate(run.constrained.kept, start=1)
        }
        removed_ids = {item.candidate_id for item in run.constrained.removed}
        assignment_map = run.bucketing.assignment_map()
        req_query = run.request.get("query") if isinstance(run.request.get("query"), dict) else {}
        parsed_meta = req_query.get("_parsed_query_understanding")
        parsed_dict = parsed_meta if isinstance(parsed_meta, dict) else {}
        query_filters = req_query.get("filters") if isinstance(req_query.get("filters"), dict) else {}
        query_preferences = (
            req_query.get("preferences")
            if isinstance(req_query.get("preferences"), dict)
            else {}
        )

        rows: list[dict[str, Any]] = []
        for item in run.scoring.items:
            c = item.candidate
            assignment = assignment_map.get(item.candidate_id)
            row: dict[str, Any] = {
                "request_id": run.request.get("request_id"),
                "query_id": run.normalized.query_id,
                "candidate_id": item.candidate_id,
                "bucket": item.bucket,
                "bucket_reason": list(item.bucket_reason),
                "risk_flags": list(item.risk_flags),
                "filtered": item.candidate_id in removed_ids,
                "rank_before_constraints": run.constrained.rank_before.get(item.candidate_id),
                "rank_after_constraints": kept_rank.get(item.candidate_id),
                "title": c.title,
                "brand": c.brand,
                "model": c.model,
                "internal_category_id": c.internal_category_id,
                "platform": c.platform,
                "stock_status": c.stock_status,
                "original_price": c.original_price,
                "coupon_price": c.coupon_price,
                "shipping_fee": c.shipping_fee,
                "final_price": c.final_price,
                "currency": c.currency,
                "rating": c.rating,
                "review_count": c.review_count,
                "sales": c.sales,
                "seller_score": c.seller_score,
                "is_self_operated": c.is_self_operated,
                "is_official_store": c.is_official_store,
                "image_similarity": c.image_similarity,
                "recall_score": c.recall_score,
                "recall_source": c.recall_source,
            }
            row["query.nl_turn"] = parsed_dict.get("nl_turn")
            row["query.had_carryover"] = parsed_dict.get("had_carryover")
            row.update(_flatten("query_filter", query_filters))
            row.update(_flatten("query_preference", query_preferences))
            row.update(_flatten("signal", assignment.signals if assignment else {}))
            row.update(_flatten("score", item.scores.to_dict()))
            rows.append(row)
        return rows

    def export_requests(
        self,
        requests: Iterable[dict[str, Any]],
        *,
        service: RerankService | None = None,
    ) -> list[dict[str, Any]]:
        svc = service or RerankService()
        rows: list[dict[str, Any]] = []
        for request in requests:
            rows.extend(self.export_run(svc.run_stages(request)))
        return rows
