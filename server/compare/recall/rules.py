"""规则扩召：品牌同义词与偏好标签 → 关键词。"""
from __future__ import annotations

BRAND_SYNONYMS: dict[str, list[str]] = {
    '华为': ['HUAWEI', '荣耀'],
    '苹果': ['Apple', 'iPhone'],
    '小米': ['Xiaomi', 'Redmi', '红米'],
    'oppo': ['OPPO', '一加', 'OnePlus'],
    'vivo': ['VIVO', 'iQOO'],
}

PREFERENCE_RULE_TAGS: dict[str, list[str]] = {
    'camera_focus': ['拍照', '影像', '相机', '摄像'],
    'gift': ['礼盒', '套装', '送礼'],
    'lightweight': ['轻薄', '便携', '轻量'],
    'value_for_money': ['性价比', '实惠'],
}


def expand_keywords_for_brand(brand: str) -> list[str]:
    b = (brand or '').strip()
    if not b:
        return []
    out = [b]
    for key, syns in BRAND_SYNONYMS.items():
        if key in b or b in key:
            out.extend(syns)
    return list(dict.fromkeys(out))


def keywords_for_rule_tags(rule_tags: list[str]) -> list[str]:
    out: list[str] = []
    for tag in rule_tags or []:
        out.extend(PREFERENCE_RULE_TAGS.get(str(tag), []))
    return list(dict.fromkeys(w for w in out if w))
