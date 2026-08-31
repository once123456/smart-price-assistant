import type { ProductItem } from '../types/product';
import type { PriceTrendResponse } from '../types/priceTrend';
import type { PurchaseDecisionResponse } from '../types/purchasePlan';

export async function mockFetchPurchaseDecision(
  item: ProductItem,
  trend?: PriceTrendResponse | null,
): Promise<PurchaseDecisionResponse> {
  const current = trend?.currentPrice ?? item.price;
  const platform = item.platformKey ?? 'jd';

  return {
    productId: item.id,
    source: 'mock',
    bestOfferSummary: {
      recommended_platform: platform,
      best_theoretical_price: current - 30,
      best_reachable_price: current - 20,
      comparison: [
        {
          platform,
          final_price: current - 20,
          theoretical_price: current - 30,
          reachable: true,
        },
        {
          platform: 'pdd',
          final_price: current - 40,
          theoretical_price: current - 40,
          reachable: false,
          reason: '仅限新人用户',
        },
      ],
    },
    decision: {
      decision: 'buy_now',
      recommended_platform: platform,
      summary: `建议在${item.platform}购买，预计到手 ¥${current - 20}`,
      why: [
        '你还没用过店铺券',
        '当前券后价低于其他可达平台',
      ],
      steps: [
        { order: 1, title: `打开${item.platform}商品页`, detail: '确认商品型号与店铺一致。' },
        { order: 2, title: '领取店铺券', detail: '在商品页或店铺首页领取满减券。' },
        { order: 3, title: '确认订单并支付', detail: `预计到手价 ¥${current - 20}。` },
      ],
      warnings: ['拼多多价格更低，但当前账号不满足新人券资格'],
    },
  };
}

/** @deprecated */
export const mockFetchPurchasePlans = mockFetchPurchaseDecision;
