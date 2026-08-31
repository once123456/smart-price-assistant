/**
 * 一级类目选项（与 server/compare/intake/mapper.py CATEGORY_L1_CANONICAL 保持同步）。
 * 修改本文件时须同步更新 mapper.py。
 */
export const CATEGORY_L1_OPTIONS = [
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
] as const;

export type CategoryL1Option = (typeof CATEGORY_L1_OPTIONS)[number];

const CATEGORY_L1_OPTION_SET = new Set<string>(CATEGORY_L1_OPTIONS);

/** mock / 旧识图结果常见别名 → 标准一级类目 */
const CATEGORY_L1_ALIASES: Record<string, CategoryL1Option> = {
  数码: '电子产品',
  数码产品: '电子产品',
  电子: '电子产品',
  电子类: '电子产品',
  鞋靴: '服饰配饰',
  服装: '服饰配饰',
  电脑办公: '办公用品',
  家庭和花园: '家居园艺',
  运动品: '运动户外',
  艺术与娱乐: '文娱',
  硬件: '五金',
  车辆和零部件: '汽配',
  商业和工业: '工商业',
  服装和配件: '服饰配饰',
  健康与美丽: '美妆个护',
  美妆: '美妆个护',
  '食品,饮料和烟草': '食品饮料',
  '食品、饮料和烟草': '食品饮料',
  动物和宠物用品: '宠物用品',
  婴儿和幼儿: '母婴',
  玩具和游戏: '玩具游戏',
  摄像头和光学: '相机光学',
  无类别: '其他',
  未知: '其他',
  未知类目: '其他',
  商品: '其他',
  'Home & Garden': '家居园艺',
  'Sporting Goods': '运动户外',
  'Arts & Entertainment': '文娱',
  Hardware: '五金',
  'Vehicles & Parts': '汽配',
  'Business & Industrial': '工商业',
  Electronics: '电子产品',
  'Apparel & Accessories': '服饰配饰',
  'Health & Beauty': '美妆个护',
  'Food, Beverages & Tobacco': '食品饮料',
  'Animals & Pet Supplies': '宠物用品',
  Furniture: '家具',
  'Baby & Toddler': '母婴',
  'Toys & Games': '玩具游戏',
  'Office Supplies': '办公用品',
  'Cameras & Optics': '相机光学',
  Other: '其他',
};

/**
 * 将任意 categoryL1 值解析为选择器可用标准项（用于表单初始化）。
 */
export function resolveCategoryL1Selection(value: string): CategoryL1Option {
  const trimmed = (value ?? '').trim();
  if (!trimmed) return '其他';
  if (CATEGORY_L1_OPTION_SET.has(trimmed)) {
    return trimmed as CategoryL1Option;
  }
  const alias = CATEGORY_L1_ALIASES[trimmed];
  if (alias) return alias;
  const lower = trimmed.toLowerCase();
  for (const [key, canonical] of Object.entries(CATEGORY_L1_ALIASES)) {
    if (key.toLowerCase() === lower) return canonical;
  }
  for (const option of CATEGORY_L1_OPTIONS) {
    if (option !== '其他' && trimmed.includes(option)) {
      return option;
    }
  }
  return '其他';
}
