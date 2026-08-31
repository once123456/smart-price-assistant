import type { HistoryRecord } from '../types/history';
import type {
  PersonalizedRankItem,
  PersonalizedRankResponse,
} from '../types/recommendation';
import type { ProductItem } from '../types/product';
import { mockDelay } from './delay';

const HOME_TASK_ID = 'home_personalized';

const RANK_POOL: {
  title: string;
  brand: string;
  base: number;
  platform: string;
  reason: string;
  badge: PersonalizedRankItem['badge'];
}[] = [
  {
    title: 'Nike Air Force 1 低帮运动鞋',
    brand: 'Nike',
    base: 429,
    platform: '京东',
    reason: '综合评分高，多平台低价',
    badge: 'hot',
  },
  {
    title: '李宁韦德之道10 篮球文化鞋',
    brand: '李宁',
    base: 299,
    platform: '拼多多',
    reason: '较均价低约 18%',
    badge: 'low_price',
  },
  {
    title: 'Sony LinkBuds S 入耳降噪',
    brand: 'Sony',
    base: 849,
    platform: '天猫',
    reason: '降噪耳机类目热销',
    badge: 'high_rating',
  },
  {
    title: 'Apple AirPods Pro 2 代',
    brand: 'Apple',
    base: 1599,
    platform: '京东',
    reason: '近期搜索热度上升',
    badge: 'for_you',
  },
  {
    title: '安踏氢跑鞋 轻量透气',
    brand: '安踏',
    base: 189,
    platform: '淘宝',
    reason: '性价比突出',
    badge: 'low_price',
  },
  {
    title: 'Keychron K8 Pro 机械键盘',
    brand: 'Keychron',
    base: 668,
    platform: '京东',
    reason: '办公外设口碑款',
    badge: 'high_rating',
  },
];

function toProductItem(
  entry: (typeof RANK_POOL)[number],
  index: number,
): ProductItem {
  const imgSeed = `rank${index}`;
  const imageUrls = [
    `https://picsum.photos/seed/${imgSeed}a/400/400`,
    `https://picsum.photos/seed/${imgSeed}b/400/400`,
  ];
  const price = entry.base;
  return {
    id: `home-rank-${index}`,
    title: entry.title,
    imageUrl: imageUrls[0],
    imageUrls,
    price,
    originalPrice: Math.round(price * 1.2),
    platform: entry.platform,
    shopType: '官方旗舰店',
    tags: ['推荐'],
    sales: 8000 - index * 600,
    rating: 4.7 - index * 0.05,
    historyLowPrice: price - 20,
  };
}

function historyHint(records: HistoryRecord[]): string | undefined {
  const latest = records[0];
  if (!latest) return undefined;
  const { brand, categoryL2 } = latest.attributes;
  if (brand && categoryL2) {
    return `根据你最近识别的 ${brand} · ${categoryL2}`;
  }
  if (categoryL2) return `根据你最近浏览的 ${categoryL2}`;
  return '根据你的识物历史';
}

function reorderByHistory(
  items: PersonalizedRankItem[],
  records: HistoryRecord[],
): PersonalizedRankItem[] {
  const latest = records[0];
  if (!latest) return items;

  const { brand, categoryL2 } = latest.attributes;
  const scored = items.map((row) => {
    let score = 0;
    const t = row.item.title.toLowerCase();
    if (brand && t.includes(brand.toLowerCase())) score += 3;
    if (categoryL2 && t.includes(categoryL2.slice(0, 2))) score += 2;
    if (row.badge === 'for_you') score += 1;
    return { row, score };
  });
  scored.sort((a, b) => b.score - a.score);
  return scored.map((s, i) => ({
    ...s.row,
    rank: i + 1,
    badge: i === 0 && s.score > 0 ? 'for_you' : s.row.badge,
    reason:
      i === 0 && s.score > 0 && historyHint(records)
        ? `与你最近识别相似`
        : s.row.reason,
  }));
}

export async function mockFetchPersonalizedRank(
  history: HistoryRecord[],
): Promise<PersonalizedRankResponse> {
  await mockDelay(500);

  const basedOnHistory = history.length > 0;
  let items: PersonalizedRankItem[] = RANK_POOL.slice(0, 6).map((entry, i) => ({
    rank: i + 1,
    item: toProductItem(entry, i),
    reason: entry.reason,
    badge: entry.badge,
  }));

  if (basedOnHistory) {
    items = reorderByHistory(items, history);
  }

  return {
    title: '推荐榜单',
    subtitle: historyHint(history) ?? '为你精选全网高性价比好物',
    items,
    basedOnHistory,
  };
}

export const HOME_RECOMMEND_TASK_ID = HOME_TASK_ID;
