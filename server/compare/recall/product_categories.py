"""商品名称关键词归类（与 APP/data/product_categories.py 同步）。"""

CATEGORY_L1_OPTIONS = (
    "家居园艺",
    "运动户外",
    "文娱",
    "五金",
    "汽配",
    "工商业",
    "电子产品",
    "服饰配饰",
    "美妆个护",
    "食品饮料",
    "宠物用品",
    "家具",
    "母婴",
    "玩具游戏",
    "办公用品",
    "相机光学",
    "其他",
)

INTERNAL_TO_L2 = {
    "名称缺失": "其他",
    "图书": "图书",
    "食品": "食品",
    "体检/服务": "体检服务",
    "书包/背包": "背包",
    "台式电脑": "台式电脑",
    "手机": "手机",
    "笔记本电脑": "笔记本电脑",
    "平板电脑": "平板电脑",
    "美妆": "美妆",
    "智能手表/手环": "智能穿戴",
    "U盘/存储": "存储",
    "充电宝": "充电宝",
    "耳机/音响": "耳机",
    "键盘鼠标": "键盘鼠标",
    "显示器/电视": "显示器",
    "相机/摄影": "相机",
    "家具": "家具",
    "帽子/服饰": "帽子",
    "运动户外": "运动户外",
    "玩具/积木": "玩具",
    "家电": "家电",
    "文具": "文具",
    "其他": "其他",
}

L2_TO_L1 = {
    "手机": "电子产品",
    "笔记本电脑": "电子产品",
    "平板电脑": "电子产品",
    "台式电脑": "电子产品",
    "智能穿戴": "电子产品",
    "存储": "电子产品",
    "充电宝": "电子产品",
    "耳机": "电子产品",
    "键盘鼠标": "办公用品",
    "显示器": "电子产品",
    "相机": "相机光学",
    "背包": "服饰配饰",
    "帽子": "服饰配饰",
    "美妆": "美妆个护",
    "食品": "食品饮料",
    "图书": "文娱",
    "家具": "家具",
    "运动户外": "运动户外",
    "玩具": "玩具游戏",
    "家电": "家居园艺",
    "文具": "办公用品",
    "体检服务": "其他",
    "其他": "其他",
}

L3_KEYWORD_LABELS = {
    "iPhone": "iPhone",
    "Redmi ": "红米",
    "红米": "红米",
    "OPPO ": "OPPO",
    "vivo ": "vivo",
    "一加 ": "一加",
    "nova ": "nova",
    "MacBook": "MacBook",
    "ThinkPad": "ThinkPad",
    "ThinkBook": "ThinkBook",
    "MateBook": "MateBook",
    "ideapad": "联想",
    "IdeaPad": "联想",
    "Apple Watch": "Apple Watch",
    "iWatch": "Apple Watch",
}

CATEGORY_RULES = [
    ("名称缺失", [""]),
    ("图书", ["文轩网", "书籍", "图书", "读本", "新华书店", "正版]", "教辅", "教材", "丛书"]),
    ("食品", ["草莓", "鱿鱼", "罐头", "西红柿", "海鲜", "零食", "即食", "下饭菜"]),
    ("体检/服务", ["体检", "爱康国宾", "ikang"]),
    ("书包/背包", ["书包", "双肩包", "背包", "电脑包", "旅行包", "登山包", "腰包", "胸包"]),
    ("台式电脑", ["台式机", "台式电脑", "分体式电脑", "电脑主机", "电脑整机"]),
    ("手机", [
        "智能手机", "5G手机", "4G手机", "二手手机", "手机 ",
        "iPhone", "Redmi ", "红米", "OPPO ", "vivo ", "荣耀",
        "Galaxy", "小米13", "小米14", "Mate 60", "Mate60", "P60", "nova ",
        "一加 ", "realme", "iQOO", "魅族", "诺基亚",
    ]),
    ("笔记本电脑", [
        "笔记本电脑", "英寸笔记本", "轻薄本", "游戏本", "商务本", "办公本", "手提电脑",
        "ThinkPad", "ThinkBook", "MacBook", "MateBook", "小新", "ideapad", "IdeaPad",
        "光影精灵", "暗影精灵", "星Book", "超级本",
    ]),
    ("平板电脑", ["平板电脑", "iPad", "ipad", "MatePad", "平板 "]),
    ("美妆", ["口红", "唇膏", "粉底液", "眼影", "香水", "护肤", "面膜", "化妆品"]),
    ("智能手表/手环", [
        "智能手表", "运动手环", "智能手环", "电话手表", "儿童手表", "华为手表", "小米手表",
        "Apple Watch", "iWatch", "苹果手表", "WATCH GT", "WATCH 3", "腕表", "Forerunner", "GARMIN",
    ]),
    ("U盘/存储", ["U盘", "优盘", "移动硬盘", "固态硬盘", "内存卡", "SD卡", "TF卡"]),
    ("充电宝", ["充电宝", "移动电源"]),
    ("耳机/音响", [
        "真无线蓝牙耳机", "无线蓝牙耳机", "蓝牙耳机充电盒", "耳机充电盒",
        "蓝牙耳机", "头戴式耳机", "入耳式耳机", "降噪耳机", "真无线耳机", "TWS耳机",
        "无线耳机", "头戴耳机", "入耳耳机", "耳麦", "耳塞", "AirPods", "airpods", "耳机",
    ]),
    ("键盘鼠标", ["机械键盘", "无线键盘", "有线键盘", "游戏键盘", "无线鼠标", "游戏鼠标"]),
    ("显示器/电视", ["显示器", "电视机", "液晶电视", "智能电视", "机顶盒", "电视遥控器"]),
    ("相机/摄影", ["单反相机", "微单相机", "数码相机", "摄像机", "拍立得", "运动相机"]),
    ("家具", ["餐桌椅", "餐桌", "书桌", "电脑桌", "办公桌", "培训桌", "会议桌", "折叠桌",
              "沙发", "衣柜", "椅子", "餐椅", "茶几", "书柜"]),
    ("帽子/服饰", ["鸭舌帽", "棒球帽", "渔夫帽", "防晒帽", "遮阳帽", "月子帽", "睡帽", "帽子", "太阳帽", "面罩"]),
    ("运动户外", ["篮球", "足球", "羽毛球拍", "乒乓球拍", "跑步机", "哑铃", "瑜伽垫", "运动服", "运动鞋"]),
    ("玩具/积木", ["积木", "乐高", "玩具", "拼装模型", "遥控车", "航空母舰模型"]),
    ("家电", ["空调", "冰箱", "洗衣机", "热水器", "电饭煲", "微波炉", "吸尘器"]),
    ("文具", ["中性笔", "钢笔", "文具盒", "打印纸", "计算专项", "工具书"]),
]


def classify(name: str) -> str:
    name = (name or "").strip()
    if not name:
        return "名称缺失"

    for category, keywords in CATEGORY_RULES:
        if category == "名称缺失":
            continue
        for kw in keywords:
            if kw in name:
                if category == "相机/摄影" and any(
                    x in name for x in ("处理器", "5G", "Redmi", "小米", "OPPO", "vivo", "GB+")
                ):
                    continue
                return category
    return "其他"


def _keywords_for_internal(internal: str) -> list[str]:
    for category, keywords in CATEGORY_RULES:
        if category == internal:
            return sorted(keywords, key=len, reverse=True)
    return []


def _keyword_matches(name: str, kw: str, internal: str) -> bool:
    if kw not in name:
        return False
    if internal == "相机/摄影" and any(
        x in name for x in ("处理器", "5G", "Redmi", "小米", "OPPO", "vivo", "GB+")
    ):
        return False
    return True


def classify_l3(name: str, internal: str) -> str:
    name = (name or "").strip()
    if not name or internal in ("名称缺失", "其他"):
        return ""
    for kw in _keywords_for_internal(internal):
        if not kw:
            continue
        if _keyword_matches(name, kw, internal):
            label = L3_KEYWORD_LABELS.get(kw, kw.strip())
            return label[:128]
    return ""


def category_l1_for(category_l2: str) -> str:
    l2 = (category_l2 or "").strip()
    if not l2:
        return "其他"
    if l2 in L2_TO_L1:
        return L2_TO_L1[l2]
    for needle, l1 in (
        ("手机", "电子产品"),
        ("电脑", "电子产品"),
        ("耳机", "电子产品"),
        ("相机", "相机光学"),
        ("运动", "运动户外"),
        ("鞋", "服饰配饰"),
        ("服", "服饰配饰"),
        ("包", "服饰配饰"),
        ("妆", "美妆个护"),
        ("护肤", "美妆个护"),
        ("食", "食品饮料"),
        ("宠", "宠物用品"),
        ("婴", "母婴"),
        ("童", "母婴"),
        ("玩具", "玩具游戏"),
        ("办公", "办公用品"),
        ("家具", "家具"),
        ("园艺", "家居园艺"),
    ):
        if needle in l2:
            return l1
    return "其他"


def classify_categories(name: str) -> tuple[str, str, str]:
    internal = classify(name)
    l2 = INTERNAL_TO_L2.get(internal, "其他")
    l1 = category_l1_for(l2)
    if l1 not in CATEGORY_L1_OPTIONS:
        l1 = "其他"
    l3 = classify_l3(name, internal)
    return l1, l2, l3


# 识图 categoryL2（客户端）→ 内部类目
L2_HINT_TO_INTERNAL: dict[str, str] = {
    "耳机": "耳机/音响",
    "存储": "U盘/存储",
    "U盘": "U盘/存储",
    "手机": "手机",
    "电脑": "笔记本电脑",
    "笔记本电脑": "笔记本电脑",
    "平板": "平板电脑",
    "平板电脑": "平板电脑",
    "充电宝": "充电宝",
    "键盘": "键盘鼠标",
    "鼠标": "键盘鼠标",
    "相机": "相机/摄影",
    "美妆": "美妆",
    "背包": "书包/背包",
}


def resolve_internal_from_l2(category_l2: str) -> str:
    hint = (category_l2 or "").strip()
    if not hint:
        return ""
    if hint in L2_HINT_TO_INTERNAL:
        return L2_HINT_TO_INTERNAL[hint]
    for needle, internal in L2_HINT_TO_INTERNAL.items():
        if needle in hint:
            return internal
    return ""


def collect_category_rule_keywords(
    query_text: str,
    *,
    anchor_l2: str = "",
) -> tuple[str, list[str], list[str]]:
    """
    从识图标题等文本提取类目规则关键词（用于 DB 模糊召回）。
    仅使用 query 中实际出现的词 + 类目锚点，避免把整类关键词 OR 进库导致误召。
    返回 (internal_category, search_keywords, category_labels)。
    """
    query_text = (query_text or "").strip()
    anchor_l2 = (anchor_l2 or "").strip()
    if not query_text and not anchor_l2:
        return "名称缺失", [], []

    internal = classify(query_text) if query_text else "名称缺失"
    if internal in ("名称缺失", "其他") and anchor_l2:
        hinted = resolve_internal_from_l2(anchor_l2)
        if hinted:
            internal = hinted
    if internal in ("名称缺失", "其他") and query_text and "耳机" in query_text:
        internal = "耳机/音响"

    keywords: list[str] = []
    categories: list[str] = []

    for _category, kws in CATEGORY_RULES:
        if _category == "名称缺失":
            continue
        for kw in kws:
            kw = (kw or "").strip()
            if len(kw) < 2 or not query_text or kw not in query_text:
                continue
            if kw not in keywords:
                keywords.append(kw)

    if internal not in ("名称缺失", "其他"):
        l2_label = INTERNAL_TO_L2.get(internal, "")
        if l2_label and l2_label not in keywords:
            keywords.insert(0, l2_label)

    if query_text:
        l1, l2, l3 = classify_categories(query_text)
    else:
        l1, l2, l3 = "", INTERNAL_TO_L2.get(internal, ""), ""

    if anchor_l2 and anchor_l2 not in (l2, l3):
        l2 = anchor_l2

    for label in (l3, l2, l1, INTERNAL_TO_L2.get(internal, ""), anchor_l2):
        label = (label or "").strip()
        if label and label not in categories and label != "其他":
            categories.append(label)

    return internal, keywords, categories
