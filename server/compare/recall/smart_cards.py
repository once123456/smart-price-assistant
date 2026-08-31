"""识别结果页快捷入口卡片：仅静态配置，点击后再由列表/详情接口召回。"""


def fetch_smart_cards(task_id: str, attributes=None) -> list:
    _ = task_id  # 保留参数以兼容 GET /smart-cards?taskId=
    attrs = attributes or {}
    category = (
        attrs.get('category')
        or attrs.get('categoryL2')
        or '商品'
    )

    return [
        {
            'id': 'lowest_price',
            'title': f'{category} · 最低价',
            'subtitle': '进入后按价格从低到高',
            'icon': 'pricetag',
            'action': {'type': 'lowest_price'},
        },
        {
            'id': 'best_rating',
            'title': f'{category} · 高好评',
            'subtitle': '进入后按好评率排序',
            'icon': 'shield-checkmark',
            'action': {'type': 'best_rating'},
        },
        {
            'id': 'compare_all',
            'title': '全部同类比价',
            'subtitle': '查看全部同类商品',
            'icon': 'sparkles',
            'action': {'type': 'compare_all'},
        },
    ]
