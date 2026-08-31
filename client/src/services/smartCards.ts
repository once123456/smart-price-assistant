import { SMART_CARDS_PATH, USE_MOCK_API } from '../constants/config';
import { mockFetchSmartCards } from '../mocks/smartCards';
import type { ProductAttributes } from '../types/recognize';
import type { SmartCard } from '../types/smartCard';
import { api } from './api';

export async function fetchSmartCards(
  taskId: string,
  attributes?: ProductAttributes,
): Promise<SmartCard[]> {
  if (USE_MOCK_API) {
    return mockFetchSmartCards(taskId, attributes);
  }
  const { data } = await api.get<{ cards: SmartCard[] }>(SMART_CARDS_PATH, {
    params: { taskId },
  });
  return data.cards;
}
