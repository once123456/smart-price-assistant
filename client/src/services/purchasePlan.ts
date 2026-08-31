import { PURCHASE_PLAN_PATH, USE_MOCK_API } from '../constants/config';
import { mockFetchPurchaseDecision } from '../mocks/purchasePlan';
import type { ProductItem } from '../types/product';
import type { PriceTrendResponse } from '../types/priceTrend';
import type { PurchaseDecisionResponse } from '../types/purchasePlan';
import { api } from './api';
import { getDeviceId } from './deviceId';

export async function fetchPurchaseDecision(
  taskId: string,
  item: ProductItem,
  trend?: PriceTrendResponse | null,
): Promise<PurchaseDecisionResponse> {
  if (USE_MOCK_API) {
    return mockFetchPurchaseDecision(item, trend);
  }
  const deviceId = await getDeviceId();
  const { data } = await api.get<PurchaseDecisionResponse>(PURCHASE_PLAN_PATH, {
    params: { taskId, productId: item.id, deviceId },
  });
  return data;
}

/** @deprecated 使用 fetchPurchaseDecision */
export const fetchPurchasePlans = fetchPurchaseDecision;
