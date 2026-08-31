export interface PlatformTheme {
  accent: string;
  muted: string;
  icon: string;
}

/** 平台 accent 色；布局/spacing 仍走 theme.ts */
export const PLATFORM_THEMES: Record<string, PlatformTheme> = {
  jd: { accent: '#e1251b', muted: 'rgba(225, 37, 27, 0.12)', icon: 'storefront' },
  taobao: { accent: '#ff5000', muted: 'rgba(255, 80, 0, 0.12)', icon: 'bag-handle' },
  tmall: { accent: '#ff0036', muted: 'rgba(255, 0, 54, 0.12)', icon: 'diamond' },
  pdd: { accent: '#e02e24', muted: 'rgba(224, 46, 36, 0.12)', icon: 'people' },
  suning: { accent: '#0070c9', muted: 'rgba(0, 112, 201, 0.12)', icon: 'flash' },
  shopify: { accent: '#96bf48', muted: 'rgba(150, 191, 72, 0.12)', icon: 'globe' },
};

export const PLATFORM_LABEL_TO_KEY: Record<string, string> = {
  京东: 'jd',
  淘宝: 'taobao',
  天猫: 'tmall',
  拼多多: 'pdd',
  苏宁: 'suning',
  Shopify: 'shopify',
};

export const PLATFORM_KEY_TO_LABEL: Record<string, string> = {
  jd: '京东',
  taobao: '淘宝',
  tmall: '天猫',
  pdd: '拼多多',
  suning: '苏宁',
  shopify: 'Shopify',
};

const DOMESTIC_PLATFORM_KEYS = new Set(['jd', 'taobao', 'tmall', 'pdd', 'suning']);

const CN_SHOP_MARKERS = [
  '自营',
  '旗舰',
  '专营',
  '专卖店',
  '百亿',
  '官方正品',
  '京东',
  '天猫',
  '淘宝',
  '拼多多',
  '苏宁',
];

export function platformKeyFromLabel(label: string): string {
  return PLATFORM_LABEL_TO_KEY[label] ?? label.toLowerCase();
}

export function platformLabelFromKey(key: string): string {
  const normalized = key.trim().toLowerCase();
  return PLATFORM_KEY_TO_LABEL[normalized] ?? key;
}

export function isDomesticShopLabel(shop: string): boolean {
  const text = shop.trim();
  if (!text) return false;
  return CN_SHOP_MARKERS.some((marker) => text.includes(marker));
}

export function resolveProductPlatformLabel(item: {
  platformKey?: string;
  platform: string;
}): string {
  const key = (item.platformKey ?? platformKeyFromLabel(item.platform)).toLowerCase();
  return platformLabelFromKey(key) || item.platform;
}

/** 商品卡片/详情展示的店铺副标题；过滤与平台不符的国内店铺称谓 */
export function resolveProductShopLabel(item: {
  platformKey?: string;
  platform: string;
  shopType?: string;
  brand?: string;
}): string | null {
  const key = (item.platformKey ?? platformKeyFromLabel(item.platform)).toLowerCase();
  const shop = (item.shopType ?? '').trim();
  const platformLabel = resolveProductPlatformLabel(item);

  if (DOMESTIC_PLATFORM_KEYS.has(key)) {
    return shop || null;
  }

  if (shop && !isDomesticShopLabel(shop)) {
    return shop;
  }

  const brand = (item.brand ?? '').trim();
  if (brand) {
    return `${brand} 官方店`;
  }

  if (key === 'shopify') {
    return '品牌直营';
  }

  return shop && shop !== platformLabel ? shop : null;
}

export function getPlatformTheme(platformKey: string, fallbackAccent: string): PlatformTheme {
  return (
    PLATFORM_THEMES[platformKey] ?? {
      accent: fallbackAccent,
      muted: `${fallbackAccent}22`,
      icon: 'storefront',
    }
  );
}
