"""RecognitionTask attributes → 统一 query_item_json。见 docs/ARCHITECTURE.md#data-contracts."""
from compare.intake.mapper import build_search_key, category_l1_for
from compare.models import RecognitionTask


def _image_url_for_task(task: RecognitionTask) -> str:
    if task.image:
        return task.image.url
    return ''


def build_query_item(task: RecognitionTask) -> dict:
    attrs = dict(task.attributes or {})
    category_l2 = (
        attrs.get('categoryL2')
        or attrs.get('category')
        or '商品'
    )
    category_l1 = attrs.get('categoryL1') or category_l1_for(category_l2)
    category_l3 = attrs.get('categoryL3') or category_l2
    brand = attrs.get('brand') or ''
    item_pvs = {
        k: v
        for k, v in attrs.items()
        if v is not None and k not in ('confidence',)
    }
    sku_pvs = {
        'color': attrs.get('color') or '',
        'storage': attrs.get('storage') or attrs.get('spec') or '',
        'spec': attrs.get('spec') or '',
    }
    return {
        'title': task.search_key or build_search_key(attrs),
        'category': str(category_l2),
        'categoryL1': str(category_l1 or ''),
        'categoryL2': str(category_l2 or ''),
        'categoryL3': str(category_l3 or ''),
        'brand': str(brand),
        'itemPvs': item_pvs,
        'skuPvs': sku_pvs,
        'image': _image_url_for_task(task),
    }
