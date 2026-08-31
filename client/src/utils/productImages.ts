import type { ProductItem } from '../types/product';

/** 无图时的稳定占位图（不依赖 BLOB 导入） */
const PLACEHOLDER_IMAGE =
  'https://placehold.co/400x400/e8e8e8/9ca3af?text=No+Image';

export function getProductImages(item: ProductItem): string[] {
  if (item.imageUrls?.length) {
    const urls = item.imageUrls.filter(Boolean);
    if (urls.length) {
      return urls;
    }
  }
  if (item.imageUrl) {
    return [item.imageUrl];
  }
  return [PLACEHOLDER_IMAGE];
}
