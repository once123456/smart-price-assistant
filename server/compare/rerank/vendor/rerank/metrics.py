from __future__ import annotations

import math
from collections import Counter
from itertools import combinations
from typing import Any, Iterable


Qrel = dict[str, Any]
RankedItem = dict[str, Any]


def _gain(relevance: int | float, gain: str = "linear") -> float:
    rel = float(relevance)
    if gain == "exp2":
        return (2.0**rel) - 1.0
    return rel


def dcg(relevances: Iterable[int | float], k: int, gain: str = "linear") -> float:
    total = 0.0
    for idx, rel in enumerate(list(relevances)[:k], start=1):
        total += _gain(rel, gain) / math.log2(idx + 1)
    return total


def ndcg(
    ranked_relevances: Iterable[int | float],
    ideal_relevances: Iterable[int | float],
    k: int,
    gain: str = "linear",
) -> float:
    actual = dcg(ranked_relevances, k, gain)
    ideal = dcg(sorted(ideal_relevances, reverse=True), k, gain)
    return actual / ideal if ideal > 0 else 0.0


def exact_match_at_1(ranked_relevances: list[int], exact_rel: int = 3) -> float:
    return 1.0 if ranked_relevances and ranked_relevances[0] == exact_rel else 0.0


def reciprocal_rank(
    ranked_relevances: list[int],
    *,
    k: int,
    min_relevance: int,
) -> float:
    for idx, rel in enumerate(ranked_relevances[:k], start=1):
        if rel >= min_relevance:
            return 1.0 / idx
    return 0.0


def badcase_at_k(ranked_relevances: list[int], k: int, bad_rel: int = 0) -> float:
    return 1.0 if any(rel == bad_rel for rel in ranked_relevances[:k]) else 0.0


def _item_key(item: RankedItem, *keys: str) -> str | None:
    for key in keys:
        value = item.get(key)
        if value not in (None, ""):
            return str(value)
    return None


def _price_bucket(item: RankedItem) -> str:
    price = item.get("final_price")
    try:
        value = float(price)
    except (TypeError, ValueError):
        return "unknown"
    if value < 100:
        return "lt_100"
    if value < 1000:
        return "100_999"
    if value < 5000:
        return "1000_4999"
    if value < 10000:
        return "5000_9999"
    return "gte_10000"


def source_diversity_at_k(items: list[RankedItem], k: int) -> float:
    top = items[:k]
    if not top:
        return 0.0
    platforms = {_item_key(item, "platform") or "unknown" for item in top}
    return len(platforms) / min(k, len(top))


def duplicate_rate_at_k(items: list[RankedItem], k: int) -> float:
    top = items[:k]
    if not top:
        return 0.0
    keys = [
        _item_key(item, "product_id", "sku_id", "spu_id", "candidate_id")
        for item in top
    ]
    counts = Counter(k for k in keys if k is not None)
    duplicate_items = sum(count - 1 for count in counts.values() if count > 1)
    return duplicate_items / len(top)


def item_distance(a: RankedItem, b: RankedItem) -> float:
    platform_diff = _item_key(a, "platform") != _item_key(b, "platform")
    seller_diff = _item_key(a, "seller_id") != _item_key(b, "seller_id")
    product_diff = _item_key(a, "product_id", "sku_id", "spu_id") != _item_key(
        b, "product_id", "sku_id", "spu_id"
    )
    price_diff = _price_bucket(a) != _price_bucket(b)
    return (
        0.4 * float(platform_diff)
        + 0.3 * float(seller_diff)
        + 0.2 * float(product_diff)
        + 0.1 * float(price_diff)
    )


def ild_at_k(items: list[RankedItem], k: int) -> float:
    top = items[:k]
    if len(top) < 2:
        return 0.0
    distances = [item_distance(a, b) for a, b in combinations(top, 2)]
    return sum(distances) / len(distances)


def qrels_to_map(qrels: Iterable[Qrel]) -> dict[str, dict[str, int]]:
    result: dict[str, dict[str, int]] = {}
    for row in qrels:
        query_id = str(row.get("query_id") or "")
        candidate_id = str(row.get("candidate_id") or "")
        if not query_id or not candidate_id:
            continue
        result.setdefault(query_id, {})[candidate_id] = int(row.get("relevance") or 0)
    return result


def ranked_items_from_response(response: dict[str, Any]) -> list[RankedItem]:
    blocks = response.get("blocks") if isinstance(response.get("blocks"), dict) else {}
    ranked: list[RankedItem] = []
    seen: set[str] = set()

    def add(candidate_id: str | None, item: dict[str, Any]) -> None:
        if not candidate_id or candidate_id in seen:
            return
        seen.add(candidate_id)
        ranked.append(item)

    for offer in blocks.get("price_compare_offers") or []:
        if not isinstance(offer, dict):
            continue
        add(
            offer.get("candidate_id"),
            {
                "candidate_id": offer.get("candidate_id"),
                "platform": offer.get("platform"),
                "seller_id": offer.get("seller_id"),
                "final_price": offer.get("final_price"),
            },
        )

    for block_name in ("similar_products", "alternatives"):
        for product in blocks.get(block_name) or []:
            if not isinstance(product, dict):
                continue
            offer = product.get("best_offer") if isinstance(product.get("best_offer"), dict) else {}
            add(
                product.get("candidate_id"),
                {
                    "candidate_id": product.get("candidate_id"),
                    "platform": offer.get("platform"),
                    "final_price": offer.get("final_price"),
                },
            )

    cluster = blocks.get("exact_match_cluster")
    if isinstance(cluster, dict):
        offer = cluster.get("best_offer") if isinstance(cluster.get("best_offer"), dict) else {}
        add(
            cluster.get("candidate_id"),
            {
                "candidate_id": cluster.get("candidate_id"),
                "product_id": cluster.get("product_id"),
                "sku_id": cluster.get("sku_id"),
                "spu_id": cluster.get("spu_id"),
                "platform": offer.get("platform"),
                "final_price": offer.get("final_price"),
            },
        )

    return ranked


def evaluate_rankings(
    rankings: dict[str, list[RankedItem]],
    qrels: Iterable[Qrel],
    *,
    ks: tuple[int, ...] = (3, 10),
    gain: str = "linear",
) -> dict[str, Any]:
    qrel_map = qrels_to_map(qrels)
    query_ids = sorted(set(qrel_map) & set(rankings))
    totals: Counter[str] = Counter()

    if not query_ids:
        return {"query_count": 0}

    for query_id in query_ids:
        items = rankings[query_id]
        rel_by_candidate = qrel_map[query_id]
        ranked_rels = [
            rel_by_candidate.get(str(item.get("candidate_id") or ""), 0)
            for item in items
        ]
        ideal_rels = list(rel_by_candidate.values())

        for k in ks:
            totals[f"ndcg@{k}"] += ndcg(ranked_rels, ideal_rels, k, gain)
        totals["exact_match@1"] += exact_match_at_1(ranked_rels)
        totals["mrr_exact@10"] += reciprocal_rank(
            ranked_rels, k=10, min_relevance=3
        )
        totals["mrr_relevant@10"] += reciprocal_rank(
            ranked_rels, k=10, min_relevance=2
        )
        totals["badcase@3"] += badcase_at_k(ranked_rels, 3)
        totals["source_diversity@10"] += source_diversity_at_k(items, 10)
        totals["duplicate_rate@10"] += duplicate_rate_at_k(items, 10)
        totals["ild@10"] += ild_at_k(items, 10)

    report: dict[str, Any] = {"query_count": len(query_ids)}
    for key, value in totals.items():
        report[key] = round(value / len(query_ids), 6)
    return report
