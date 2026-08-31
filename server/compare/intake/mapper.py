"""识别任务 attributes ↔ 客户端 RecognizeResult 字段映射。"""
from typing import List

# 客户端/API 使用的一级类目标准名（与 prompt、归一化一致）。
# 须与 client/src/constants/categories.ts CATEGORY_L1_OPTIONS 保持同步。
CATEGORY_L1_CANONICAL: tuple[str, ...] = (
    '家居园艺',
    '运动户外',
    '文娱',
    '五金',
    '汽配',
    '工商业',
    '电子产品',
    '服饰配饰',
    '美妆个护',
    '食品饮料',
    '宠物用品',
    '家具',
    '母婴',
    '玩具游戏',
    '办公用品',
    '相机光学',
    '其他',
)

_CATEGORY_L1_ALLOWED_ZH = set(CATEGORY_L1_CANONICAL)

# 旧 prompt、英文类目、常见模型变体 → 标准名
_CATEGORY_L1_ALIASES: dict[str, str] = {
    # 旧版中文 prompt
    '家庭和花园': '家居园艺',
    '运动品': '运动户外',
    '艺术与娱乐': '文娱',
    '硬件': '五金',
    '车辆和零部件': '汽配',
    '商业和工业': '工商业',
    '电子': '电子产品',
    '电子类': '电子产品',
    '数码': '电子产品',
    '数码产品': '电子产品',
    '服装和配件': '服饰配饰',
    '服装': '服饰配饰',
    '鞋靴': '服饰配饰',
    '健康与美丽': '美妆个护',
    '美妆': '美妆个护',
    '食品,饮料和烟草': '食品饮料',
    '食品、饮料和烟草': '食品饮料',
    '动物和物供应': '宠物用品',
    '动物和宠物用品': '宠物用品',
    '婴儿和幼儿': '母婴',
    '玩具和游戏': '玩具游戏',
    '摄像头和光学': '相机光学',
    '无类别': '其他',
    '未知': '其他',
    '未知类目': '其他',
    '商品': '其他',
    # 英文 Shopify / Google taxonomy
    'Home & Garden': '家居园艺',
    'Sporting Goods': '运动户外',
    'Arts & Entertainment': '文娱',
    'Hardware': '五金',
    'Vehicles & Parts': '汽配',
    'Business & Industrial': '工商业',
    'Electronics': '电子产品',
    'Apparel & Accessories': '服饰配饰',
    'Health & Beauty': '美妆个护',
    'Food, Beverages & Tobacco': '食品饮料',
    'Animals & Pet Supplies': '宠物用品',
    'Furniture': '家具',
    'Baby & Toddler': '母婴',
    'Toys & Games': '玩具游戏',
    'Office Supplies': '办公用品',
    'Cameras & Optics': '相机光学',
    'Other': '其他',
}

_CATEGORY_L1_ALLOWED = set(_CATEGORY_L1_ALIASES.keys()) | _CATEGORY_L1_ALLOWED_ZH

_DEFAULT_SCENE_BY_L2 = {
    '手机': '日常 / 通讯',
    '耳机': '通勤 / 学习',
    '笔记本': '办公 / 学习',
    '运动鞋': '日常通勤 / 运动',
    '键盘': '办公 / 编程',
}

_RECOGNITION_STRING_FIELDS = (
    'productTitle',
    'categoryL1', 'categoryL2', 'categoryL3', 'brand', 'model',
    'color', 'storage', 'spec', 'material', 'scene',
    'description',
)


def build_search_key(attrs: dict) -> str:
    parts = []
    for key in (
        'productTitle',
        'brand', 'model', 'categoryL1', 'category', 'categoryL2',
        'categoryL3', 'color', 'storage', 'spec',
    ):
        val = (attrs or {}).get(key)
        if val:
            parts.append(str(val))
    # 允许为空：由调用方决定是否兜底
    return ' '.join(parts)


def category_l1_prompt_options() -> list[str]:
    """供识图 prompt 使用的一级类目名单（不含「其他」）。"""
    return [name for name in CATEGORY_L1_CANONICAL if name != '其他']


def category_l1_client_options() -> list[str]:
    """供客户端一级类目选择器使用（含「其他」）。"""
    return list(CATEGORY_L1_CANONICAL)


def _normalize_category_l1(category_l1: str) -> str:
    val = (category_l1 or '').strip()
    if not val:
        return '其他'
    if val in _CATEGORY_L1_ALLOWED_ZH:
        return val
    if val in _CATEGORY_L1_ALIASES:
        return _CATEGORY_L1_ALIASES[val]
    lower = val.lower()
    for alias, canonical in _CATEGORY_L1_ALIASES.items():
        if alias.lower() == lower:
            return canonical
    # 包含关系兜底：如「电子类产品」→ 电子产品
    for canonical in CATEGORY_L1_CANONICAL:
        if canonical != '其他' and canonical in val:
            return canonical
    return '其他'


def _normalize_product_title(title: str, *, fallback_parts: List[str]) -> str:
    """标题允许为空，不再做 'Product' 兜底。"""
    _ = fallback_parts
    raw = (title or '').strip()
    raw = ' '.join(raw.split())
    return raw[:200]


def category_l1_for(category_l2: str) -> str:
    """根据二级类目推断一级类目（query_item 兜底）。"""
    l2 = (category_l2 or '').strip()
    if not l2:
        return '其他'
    rules: tuple[tuple[str, str], ...] = (
        ('手机', '电子产品'),
        ('耳机', '电子产品'),
        ('电脑', '电子产品'),
        ('笔记本', '电子产品'),
        ('键盘', '电子产品'),
        ('相机', '相机光学'),
        ('运动', '运动户外'),
        ('鞋', '服饰配饰'),
        ('服', '服饰配饰'),
        ('包', '服饰配饰'),
        ('妆', '美妆个护'),
        ('护肤', '美妆个护'),
        ('食', '食品饮料'),
        ('饮', '食品饮料'),
        ('宠', '宠物用品'),
        ('婴', '母婴'),
        ('童', '母婴'),
        ('玩具', '玩具游戏'),
        ('办公', '办公用品'),
        ('家具', '家具'),
        ('Garden', '家居园艺'),
        ('园艺', '家居园艺'),
    )
    for needle, l1 in rules:
        if needle in l2:
            return l1
    return '其他'


def _clamp_confidence(value) -> float:
    try:
        c = float(value)
    except (TypeError, ValueError):
        return 0.0
    return max(0.0, min(1.0, c))


def normalize_recognition_attrs(raw: dict) -> dict:
    """将豆包识图 JSON 归一化为内部 attributes（对齐 SPU 三级类目）。"""
    src = dict(raw or {})
    out = {}
    for key in _RECOGNITION_STRING_FIELDS:
        val = src.get(key)
        out[key] = str(val).strip() if val is not None else ''

    # 兼容模型输出 product_title（snake_case）
    if not out.get('productTitle'):
        pt = src.get('product_title')
        out['productTitle'] = str(pt).strip() if pt is not None else ''

    out['confidence'] = _clamp_confidence(src.get('confidence'))

    category_l2 = (out.get('categoryL2') or str(src.get('category') or '')).strip()
    # 允许为空：客户端可手动填写；召回侧自行处理空值分支
    out['categoryL2'] = category_l2
    out['category'] = category_l2
    out['categoryL1'] = _normalize_category_l1(out.get('categoryL1', ''))

    # categoryL3 允许为空（不再用 L2 兜底）

    out['productTitle'] = _normalize_product_title(
        out.get('productTitle', ''),
        fallback_parts=[
            out.get('brand', ''),
            out.get('model', '') or out.get('style', ''),
            out.get('categoryL3', '') or out.get('categoryL2', ''),
        ],
    )

    if out.get('model') and not out.get('spec'):
        out['spec'] = out['storage'] or ''
    if out.get('storage') and not out.get('spec'):
        out['spec'] = out['storage']

    return out


def attrs_to_client_recognize(
    task_id: str,
    image_url: str,
    attrs: dict,
    search_key: str = '',
) -> dict:
    a = normalize_recognition_attrs(attrs)
    category_l2 = a.get('categoryL2') or ''
    category_l1 = _normalize_category_l1(a.get('categoryL1') or '')
    model = a.get('model') or ''
    storage = a.get('storage') or a.get('spec') or ''
    return {
        'taskId': task_id,
        'imageUrl': image_url or '',
        'searchKey': search_key or build_search_key(a),
        'productTitle': a.get('productTitle') or '',
        'categoryL1': category_l1,
        'categoryL2': category_l2,
        'categoryL3': a.get('categoryL3') or '',
        'description': a.get('description') or '',
        'brand': a.get('brand') or '',
        'color': a.get('color') or '',
        'style': a.get('style') or model,
        'scene': a.get('scene') or _DEFAULT_SCENE_BY_L2.get(category_l2, ''),
        'spec': a.get('spec') or storage,
        'material': a.get('material') or '',
        'confidence': a.get('confidence'),
    }


def merge_client_into_attrs(attrs: dict, body: dict) -> dict:
    merged = normalize_recognition_attrs(attrs)
    if not body:
        return merged

    direct = (
        'brand', 'color', 'confidence', 'material', 'scene',
        'categoryL1', 'categoryL2', 'categoryL3', 'style', 'spec', 'storage',
        'category', 'model',
        'description',
        'productTitle',
    )
    for key in direct:
        if key in body and body[key] is not None:
            merged[key] = body[key]

    if body.get('categoryL2') is not None:
        merged['category'] = body['categoryL2']
    elif body.get('category') is not None:
        merged['category'] = body['category']
        merged['categoryL2'] = body['category']

    if body.get('categoryL3') is not None:
        merged['categoryL3'] = body['categoryL3']
    if body.get('description') is not None:
        merged['description'] = str(body.get('description') or '').strip()

    if body.get('style') is not None:
        merged['model'] = body['style']
    elif body.get('model') is not None:
        merged['model'] = body['model']

    if body.get('spec') is not None:
        merged['storage'] = body['spec']
        merged['spec'] = body['spec']
    elif body.get('storage') is not None:
        merged['storage'] = body['storage']
        merged['spec'] = body['storage']

    if 'confidence' in body and body['confidence'] is not None:
        merged['confidence'] = _clamp_confidence(body['confidence'])

    return normalize_recognition_attrs(merged)
