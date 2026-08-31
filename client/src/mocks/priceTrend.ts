import type { PriceTrendResponse } from '../types/priceTrend';

export async function mockFetchPriceTrend(
  taskId: string,
  productId?: string,
  title?: string,
): Promise<PriceTrendResponse> {
  const seed = (taskId.length + (productId?.length ?? 0)) % 97;
  const base = 200 + (seed % 300);
  const points = Array.from({ length: 30 }, (_, i) => {
    const d = new Date();
    d.setDate(d.getDate() - (29 - i));
    const jitter = Math.sin(i * 0.5 + seed) * 40 + (i % 5) * 8;
    return {
      date: `${d.getMonth() + 1}/${d.getDate()}`,
      price: Math.round(base + jitter),
    };
  });
  const prices = points.map((p) => p.price);
  const lowestPrice = Math.min(...prices);
  const lowestIdx = prices.indexOf(lowestPrice);

  return {
    productId,
    title: title ?? '商品历史价格',
    currentPrice: prices[prices.length - 1],
    lowestPrice,
    lowestPriceDaysAgo: 29 - lowestIdx,
    points,
  };
}
