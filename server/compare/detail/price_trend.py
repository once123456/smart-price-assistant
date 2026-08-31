"""价格走势：PriceSnapshot 优先，不足时用确定性占位曲线。"""

import math
from datetime import date, timedelta

from compare.detail.product import resolve_detail_product_item
from compare.models import PriceSnapshot
from compare.providers.registry import get_price_forecast_provider


def _deterministic_points(base_price: float, product_id: str, days: int = 30) -> list:
    seed = sum(ord(c) for c in (product_id or '')) or 1
    today = date.today()
    points = []
    price = base_price
    for i in range(days):
        d = today - timedelta(days=days - 1 - i)
        jitter = math.sin(i * 0.45 + seed * 0.01) * (base_price * 0.03)
        wave = (i % 7 - 3) * (base_price * 0.005)
        price = max(1.0, base_price + jitter + wave)
        points.append({'date': d.isoformat(), 'price': round(price, 2)})
    return points


def _snapshots_to_points(product_id: str, days: int = 30) -> list:
    since = date.today() - timedelta(days=days - 1)
    rows = PriceSnapshot.objects.filter(
        product_id=product_id,
        recorded_at__gte=since,
    ).order_by('recorded_at')
    return [
        {'date': r.recorded_at.isoformat(), 'price': round(float(r.price), 2)}
        for r in rows
    ]


def _stats_from_points(points: list) -> dict:
    if not points:
        return {
            'currentPrice': 0,
            'lowestPrice': 0,
            'lowestPriceDaysAgo': 0,
        }
    prices = [p['price'] for p in points]
    current = prices[-1]
    lowest = min(prices)
    lowest_idx = prices.index(lowest)
    days_ago = len(prices) - 1 - lowest_idx
    return {
        'currentPrice': current,
        'lowestPrice': lowest,
        'lowestPriceDaysAgo': days_ago,
    }


def fetch_price_trend(task_id: str, product_id=None) -> dict:
    item = resolve_detail_product_item(task_id or '', product_id or '')

    base_price = float(item['price']) if item else 3999.0
    title = (item or {}).get('title') or (item or {}).get('name') or '商品历史价格'
    pid = product_id or (item or {}).get('id') or ''

    points = _snapshots_to_points(pid) if pid else []
    if len(points) < 2:
        points = _deterministic_points(base_price, pid or task_id or 'default')

    stats = _stats_from_points(points)
    forecast = get_price_forecast_provider().forecast(pid, points)

    return {
        'productId': pid,
        'title': title,
        'currentPrice': stats['currentPrice'],
        'lowestPrice': stats['lowestPrice'],
        'lowestPriceDaysAgo': stats['lowestPriceDaysAgo'],
        'points': points,
        'forecastPoints': forecast,
    }
