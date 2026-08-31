/** 电商爬虫式摘要字段（非真实商品描述） */
const LISTING_MARKERS = ['店铺：', '价格：', '类目：', '评论：', '链接：'] as const;

/** 是否应在 UI 展示商品 description（过滤 listing 风格拼接文案） */
export function shouldShowProductDescription(
  description: string | undefined | null,
): boolean {
  const text = (description ?? '').trim();
  if (!text) return false;
  if (text.startsWith('店铺：')) return false;
  const hits = LISTING_MARKERS.filter((m) => text.includes(m)).length;
  return hits < 2;
}
