import type { PlatformSummary, PlatformSummaryResponse } from '../types/platformSummary';
import type { ProductItem } from '../types/product';
import { platformKeyFromLabel } from '../constants/platforms';
import { mockDelay } from './delay';
import { buildMockProductPool } from './products';

function applyLowestPriceCard(items: ProductItem[]): ProductItem[] {
  return [...items].sort((a, b) => a.price - b.price).slice(0, 50);
}

function mockDiscount(taskId: string, platformKey: string) {
  let seed = 0;
  for (const ch of `${taskId}:${platformKey}`) {
    seed = (seed * 31 + ch.charCodeAt(0)) >>> 0;
  }
  const hasCoupon = seed % 3 !== 0;
  const maxSavings = Math.round(10 + (seed % 120));
  const discountTags: string[] = [];
  if (hasCoupon) discountTags.push('券');
  if (seed % 2 === 0) discountTags.push('满减');
  if (seed % 5 === 0) discountTags.push('补贴');
  return { hasCoupon, maxSavings, discountTags };
}

function buildSummaryFromItems(
  taskId: string,
  items: ProductItem[],
): PlatformSummaryResponse {
  const groups = new Map<string, ProductItem[]>();
  for (const it of items) {
    const key = it.platformKey ?? platformKeyFromLabel(it.platform);
    const list = groups.get(key) ?? [];
    list.push(it);
    groups.set(key, list);
  }

  if (groups.size === 0) {
    return {
      taskId,
      totalSkuCount: 0,
      platforms: [],
      recommendedPlatformKey: '',
    };
  }

  const allMinPrices = [...groups.values()].map((grp) =>
    Math.min(...grp.map((i) => i.price)),
  );
  const globalMin = Math.min(...allMinPrices);
  const maxRecall = Math.max(...[...groups.values()].map((g) => g.length));

  const summaries: PlatformSummary[] = [...groups.entries()].map(([platformKey, grp]) => {
    const prices = grp.map((i) => i.price);
    const minPrice = Math.min(...prices);
    const avgPrice = Math.round(prices.reduce((a, b) => a + b, 0) / prices.length);
    const highConfidenceCount = Math.ceil(grp.length * 0.6);
    const discount = mockDiscount(taskId, platformKey);
    const officialCount = grp.filter(
      (i) => i.shopType.includes('官方') || i.shopType.includes('自营'),
    ).length;
    const tags: string[] = [];
    if (minPrice <= globalMin * 1.01) tags.push('低价优先');
    if (grp.length >= maxRecall - 1) tags.push('选择多');
    if (officialCount / grp.length >= 0.4) tags.push('自营稳');
    if (discount.maxSavings >= 60 || discount.discountTags.length >= 2) tags.push('折扣强');

    const priceRank = [...allMinPrices].sort((a, b) => a - b).indexOf(minPrice) + 1;
    const priceBand =
      minPrice <= globalMin * 1.02 ? '偏低' : minPrice <= globalMin * 1.15 ? '居中' : '偏高';

    const recallNorm = grp.length / maxRecall;
    const priceNorm = Math.max(
      0,
      Math.min(1, 1 - ((minPrice - globalMin) / Math.max(globalMin, 1)) * 0.5),
    );
    const discountNorm = Math.min(1, discount.maxSavings / 100);
    const tagNorm = Math.min(1, tags.length / 4);
    const score =
      Math.round(
        (0.35 * priceNorm + 0.25 * recallNorm + 0.25 * discountNorm + 0.15 * tagNorm) *
          10000,
      ) / 10000;

    return {
      platformKey,
      platformLabel: grp[0].platform,
      rank: 0,
      score,
      recommendReason: '',
      recallCount: grp.length,
      highConfidenceCount,
      minPrice,
      avgPrice,
      priceBand,
      priceRank,
      hasCoupon: discount.hasCoupon,
      maxSavings: discount.maxSavings,
      discountTags: discount.discountTags,
      tags,
    };
  });

  summaries.sort((a, b) => a.minPrice - b.minPrice || b.score - a.score);
  summaries.forEach((s, i) => {
    s.rank = i + 1;
    if (i === 0) {
      s.recommendReason = `建议优先去 ${s.platformLabel} 浏览：召回 ${s.recallCount} 件相关商品，最低价 ¥${s.minPrice}，价格${s.priceBand}。`;
    } else {
      s.recommendReason = `${s.platformLabel} 召回 ${s.recallCount} 件，最低价 ¥${s.minPrice}，可作为备选入口对比浏览。`;
    }
  });

  const recommended = summaries[0];
  return {
    taskId,
    totalSkuCount: items.length,
    platforms: summaries,
    recommendedPlatformKey: recommended?.platformKey ?? '',
    aiDecision: recommended
      ? {
          recommended_platform: recommended.platformKey,
          summary: recommended.recommendReason,
          why: [`${recommended.platformLabel} 可达最低价 ¥${recommended.minPrice}`],
          warnings: summaries[1]
            ? [`${summaries[1].platformLabel} 可作为备选，最低价 ¥${summaries[1].minPrice}`]
            : [],
        }
      : undefined,
    bestOfferSummary: recommended
      ? {
          recommended_platform: recommended.platformKey,
          best_theoretical_price: recommended.minPrice,
          best_reachable_price: recommended.minPrice,
          comparison: summaries.map((s) => ({
            platform: s.platformKey,
            final_price: s.minPrice,
            theoretical_price: s.minPrice,
            reachable: true,
          })),
        }
      : undefined,
  };
}

export async function mockFetchPlatformSummary(
  taskId: string,
): Promise<PlatformSummaryResponse> {
  await mockDelay(700);
  const items = applyLowestPriceCard(buildMockProductPool(taskId));
  return buildSummaryFromItems(taskId, items);
}
