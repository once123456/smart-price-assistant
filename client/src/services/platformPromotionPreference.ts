import { PLATFORM_PROMOTION_PREFERENCE_PATH, USE_MOCK_API } from '../constants/config';
import { api } from './api';
import { getDeviceId } from './deviceId';

export interface PromotionPreferencePayload {
  taskId: string;
  platformKey: string;
  promotionModel: string;
  promotionId: number;
  optedOut: boolean;
}

export async function patchPlatformPromotionPreference(
  payload: PromotionPreferencePayload,
): Promise<void> {
  if (USE_MOCK_API) {
    return;
  }
  const deviceId = await getDeviceId();
  await api.patch(PLATFORM_PROMOTION_PREFERENCE_PATH, {
    deviceId,
    taskId: payload.taskId,
    platformKey: payload.platformKey,
    promotionModel: payload.promotionModel,
    promotionId: payload.promotionId,
    optedOut: payload.optedOut,
  });
}
