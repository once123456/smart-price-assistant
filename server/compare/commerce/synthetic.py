"""确定性合成多平台报价（列表/详情 API 展示用）。"""

import hashlib

SYNTHETIC_SHOP_CHOICES = ('淘宝', '京东', '苏宁易购', '拼多多', '天猫')


def _digest(key: str) -> int:
    return int(hashlib.sha256(key.encode('utf-8')).hexdigest()[:12], 16)


def _unit(key: str, salt: str) -> float:
    return (_digest(f'{key}:{salt}') % 10_000) / 10_000.0


def _synthetic_shop_name(platform_key: str, index: int, brand: str = '') -> str:
    key = (platform_key or 'shopify').strip().lower()
    if key in ('jd', 'tmall', 'taobao', 'pdd', 'suning'):
        shop = SYNTHETIC_SHOP_CHOICES[index % len(SYNTHETIC_SHOP_CHOICES)]
        if key == 'jd':
            return f'{shop}自营' if shop == '京东' else f'{shop}第三方'
        return f'{shop}专营店'
    brand_clean = (brand or '').strip()
    if brand_clean:
        return f'{brand_clean} Store {index + 1}'
    return f'Brand Store {index + 1}'


def synthetic_offer_variants(
    base_price: float,
    key: str,
    count: int,
    platform_key: str = 'shopify',
    brand: str = '',
) -> list[dict]:
    """在 base_price 附近 ±10% 生成确定性合成报价。"""
    if count <= 0 or base_price <= 0:
        return []
    out: list[dict] = []
    for i in range(count):
        delta = _unit(key, f'synth_price_{i}') * 0.20 - 0.10
        price = round(max(0.01, base_price * (1.0 + delta)), 2)
        out.append({
            'price': price,
            'shop_name': _synthetic_shop_name(platform_key, i, brand),
            'platform': platform_key,
            'is_synthetic': True,
        })
    return out
