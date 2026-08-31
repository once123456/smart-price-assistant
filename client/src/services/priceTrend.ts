import { PRICE_TREND_PATH, USE_MOCK_API } from '../constants/config';
import { mockFetchPriceTrend } from '../mocks/priceTrend';
import type { PriceTrendResponse } from '../types/priceTrend';
import { api } from './api';

export async function fetchPriceTrend(
  taskId: string,
  productId?: string,
  title?: string,
): Promise<PriceTrendResponse> {
  if (USE_MOCK_API) {
    return mockFetchPriceTrend(taskId, productId, title);
  }
  const { data } = await api.get<PriceTrendResponse>(PRICE_TREND_PATH, {
    params: { taskId, productId },
  });
  return data;
}
