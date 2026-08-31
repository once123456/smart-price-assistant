import type { ProductFilters } from '../types/filter';
import type {
  FetchProductsParams,
  ProductItem,
  ProductListResponse,
  SortOrder,
  SortType,
} from '../types/product';
import type { SmartCardActionType } from '../types/smartCard';
import { mockDelay } from './delay';
import { taskSeed } from './recognize';
import { platformKeyFromLabel } from '../constants/platforms';

const PLATFORMS = ['京东', '淘宝', '拼多多', '天猫', '苏宁'];

export function buildMockProductPool(taskId: string): ProductItem[] {
  const seed = taskSeed(taskId);
  return baseProducts(seed);
}

function baseProducts(seed: number): ProductItem[] {
  const templates = [
    [
      { title: 'Nike Air Force 1 低帮运动鞋 男女同款', brand: 'Nike', base: 459 },
      { title: 'Nike Court Vision 休闲板鞋', brand: 'Nike', base: 389 },
      { title: 'Adidas SUPERSTAR 贝壳头经典鞋', brand: 'Adidas', base: 499 },
      { title: '李宁韦德之道10 篮球文化鞋', brand: '李宁', base: 329 },
      { title: '安踏氢跑鞋 轻量透气', brand: '安踏', base: 199 },
      { title: 'New Balance 574 复古跑鞋', brand: 'NB', base: 419 },
      { title: '特步160X 竞速跑鞋', brand: '特步', base: 359 },
      { title: '匹克态极 休闲运动鞋', brand: '匹克', base: 279 },
    ],
    [
      { title: 'Sony WH-1000XM5 头戴降噪耳机', brand: 'Sony', base: 2199 },
      { title: 'Sony LinkBuds S 入耳降噪', brand: 'Sony', base: 899 },
      { title: 'Apple AirPods Pro 2 代', brand: 'Apple', base: 1699 },
      { title: 'BOSE QC Ultra 头戴式', brand: 'BOSE', base: 2599 },
      { title: '漫步者 Lolli Pro3 降噪', brand: '漫步者', base: 299 },
      { title: '小米 Buds 5 Pro', brand: '小米', base: 699 },
      { title: '华为 FreeBuds Pro 3', brand: '华为', base: 999 },
      { title: '杂牌蓝牙5.3 入耳耳机', brand: '杂牌', base: 49 },
    ],
    [
      { title: 'Keychron K8 Pro 机械键盘 87键', brand: 'Keychron', base: 698 },
      { title: 'Keychron Q1 Pro 铝坨坨', brand: 'Keychron', base: 998 },
      { title: '罗技 MX Keys 办公键盘', brand: '罗技', base: 499 },
      { title: '雷蛇黑寡妇 V4 游戏键盘', brand: '雷蛇', base: 899 },
      { title: 'ikbc C87 机械键盘', brand: 'ikbc', base: 399 },
      { title: '达尔优 A87 三模键盘', brand: '达尔优', base: 259 },
      { title: '无品牌 87键 办公键盘', brand: '杂牌', base: 79 },
      { title: 'Cherry MX 3.0S 机械键盘', brand: 'Cherry', base: 799 },
    ],
  ];

  const set = templates[seed] ?? templates[0];
  const shopTypes = ['自营', '官方旗舰店', '百亿补贴', '第三方', '官方正品'];

  return set.flatMap((t, i) =>
    PLATFORMS.map((platform, pi) => {
      const offset = (i * 17 + pi * 23 + seed * 11) % 80;
      const price = Math.round(t.base + offset - 40);
      const originalPrice = Math.round(price * 1.25);
      const tags: string[] = [];
      const st = shopTypes[(i + pi) % shopTypes.length];
      if (st.includes('自营')) tags.push('自营');
      if (st.includes('官方')) tags.push('官方正品');
      if (st.includes('百亿')) tags.push('百亿补贴');
      if (price < t.base - 20) tags.push('低价爆款');

      const imgBase = `${seed}${i}${pi}`;
      const imageUrls = [
        `https://picsum.photos/seed/${imgBase}a/480/480`,
        `https://picsum.photos/seed/${imgBase}b/480/480`,
        `https://picsum.photos/seed/${imgBase}c/480/480`,
        `https://picsum.photos/seed/${imgBase}d/480/480`,
      ];

      return {
        id: `${seed}-${i}-${pi}`,
        title: `【${platform}】${t.title}`,
        description: `${t.brand} 经典款，舒适透气，适合日常穿着与通勤。`,
        categoryL1: 'Apparel & Accessories',
        categoryL2: 'Shoes',
        brand: t.brand,
        isSecondhand: false,
        imageUrl: imageUrls[0],
        imageUrls,
        price: Math.max(29, price),
        originalPrice,
        platformKey: platformKeyFromLabel(platform),
        platform,
        shopType: st,
        tags,
        sales: 1000 + ((i + pi) * 137) % 50000,
        rating: 4.2 + ((i + pi) % 8) / 10,
        historyLowPrice: Math.max(29, price - 30 - (pi % 3) * 10),
      } satisfies ProductItem;
    }),
  );
}

function applyCardAction(
  items: ProductItem[],
  type?: SmartCardActionType,
): ProductItem[] {
  switch (type) {
    case 'official_only':
      return items.filter(
        (p) =>
          p.shopType.includes('官方') ||
          p.tags.includes('官方正品') ||
          p.tags.includes('自营'),
      );
    case 'similar_style':
      return items.slice(0, Math.ceil(items.length * 0.6));
    case 'price_trend':
      return [...items].sort(
        (a, b) => (a.historyLowPrice ?? a.price) - (b.historyLowPrice ?? b.price),
      );
    case 'precise_filter':
      return items.filter((p) => p.price < 800);
    case 'hot_sales':
      return [...items].sort((a, b) => (b.sales ?? 0) - (a.sales ?? 0));
    case 'lowest_price':
    default:
      return [...items].sort((a, b) => a.price - b.price);
  }
}

function applyFilters(items: ProductItem[], filters?: ProductFilters): ProductItem[] {
  if (!filters) return items;
  return items.filter((p) => {
    if (filters.maxPrice != null && p.price > filters.maxPrice) return false;
    if (filters.minPrice != null && p.price < filters.minPrice) return false;
    if (filters.color && !p.title.includes(filters.color)) return false;
    if (filters.minRating != null && (p.rating ?? 0) < filters.minRating) return false;
    if (filters.excludeBrands?.some((b) => p.title.includes(b) || p.shopType.includes(b)))
      return false;
    if (filters.keyword === '女' && !p.title.match(/女|女生|女款/)) return false;
    if (filters.keyword === '男' && !p.title.match(/男|男生|男款|男女/)) return false;
    if (
      filters.keyword &&
      filters.keyword !== '女' &&
      filters.keyword !== '男' &&
      !p.title.includes(filters.keyword)
    ) {
      return false;
    }
    return true;
  });
}

function recommendScore(item: ProductItem): number {
  return (
    (item.rating ?? 0) * 0.4 +
    (item.sales ?? 0) * 0.00001 -
    item.price * 0.001
  );
}

function applySort(
  items: ProductItem[],
  sort: SortType = 'recommend',
  sortOrder: SortOrder = 'desc',
): ProductItem[] {
  const desc = sortOrder === 'desc';
  const list = [...items];

  const sortByNumber = (pick: (p: ProductItem) => number) =>
    list.sort((a, b) => (desc ? pick(b) - pick(a) : pick(a) - pick(b)));

  switch (sort) {
    case 'price_asc':
      return sortByNumber((p) => p.price);
    case 'sales':
      return sortByNumber((p) => p.sales ?? 0);
    case 'rating':
      return sortByNumber((p) => p.rating ?? 0);
    case 'near_history_low':
      return sortByNumber(
        (p) => p.price - (p.historyLowPrice ?? p.price),
      );
    case 'recommend':
    default:
      return list.sort((a, b) =>
        desc ? recommendScore(b) - recommendScore(a) : recommendScore(a) - recommendScore(b),
      );
  }
}

function calcStats(items: ProductItem[]) {
  if (items.length === 0) {
    return { minPrice: 0, avgPrice: 0, maxSpread: 0, lowestPlatform: '-' };
  }
  const prices = items.map((i) => i.price);
  const minPrice = Math.min(...prices);
  const avgPrice = Math.round(prices.reduce((a, b) => a + b, 0) / prices.length);
  const maxSpread = Math.max(...prices) - minPrice;
  const lowest = items.find((i) => i.price === minPrice);
  const savingsPct =
    avgPrice > 0 ? Math.round(((avgPrice - minPrice) / avgPrice) * 100) : 0;
  const platform = lowest?.platform ?? '未知平台';
  const summaryParts = [
    `在 ${items.length} 条比价结果中，全网最低 ¥${minPrice}，平台均价 ¥${avgPrice}。`,
    maxSpread > 0 ? `同款最高价差约 ¥${maxSpread}。` : '',
    savingsPct > 0
      ? `最低价较均价低约 ${savingsPct}%，${platform} 当前报价最优。`
      : `${platform} 当前报价最优。`,
  ];
  const highlights: string[] = [];
  if (savingsPct >= 8) {
    highlights.push(`最低价较均价低约 ${savingsPct}%，建议优先关注 ${platform}`);
  }
  if (maxSpread >= 50) {
    highlights.push('跨平台价差明显，下单前核对规格、运费与售后');
  }
  if (items.length >= 5) {
    highlights.push(`已聚合 ${items.length} 条结果，可用自然语言进一步缩小范围`);
  }
  return {
    minPrice,
    avgPrice,
    maxSpread,
    lowestPlatform: lowest?.platform,
    summary: summaryParts.filter(Boolean).join(''),
    highlights: highlights.slice(0, 3),
    summaryStatus: 'ready' as const,
  };
}

function filterByPlatforms(items: ProductItem[], platforms?: string[]): ProductItem[] {
  if (!platforms?.length) return items;
  const keys = new Set(platforms.map((p) => p.toLowerCase()));
  return items.filter((p) => {
    const key = (p.platformKey ?? platformKeyFromLabel(p.platform)).toLowerCase();
    return keys.has(key) || platforms.includes(p.platform);
  });
}

export async function mockFetchProducts(
  params: FetchProductsParams,
): Promise<ProductListResponse> {
  await mockDelay(900);
  const page = params.page ?? 1;
  const pageSize = params.pageSize ?? 10;

  let items = buildMockProductPool(params.taskId);
  items = applyCardAction(items, params.cardAction?.type);
  items = filterByPlatforms(
    items,
    params.platforms?.length
      ? params.platforms
      : params.platform
        ? [params.platform]
        : undefined,
  );
  items = applyFilters(items, params.filters);
  items = applySort(items, params.sort, params.sortOrder ?? 'desc');

  const total = items.length;
  const start = (page - 1) * pageSize;
  const slice = items.slice(start, start + pageSize);

  return {
    items: slice,
    stats: calcStats(items),
    total,
    page,
    hasMore: start + pageSize < total,
  };
}
