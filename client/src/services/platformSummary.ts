import { PLATFORM_SUMMARY_PATH, USE_MOCK_API } from '../constants/config';
import { mockFetchPlatformSummary } from '../mocks/platformSummary';
import type { PlatformSummaryResponse } from '../types/platformSummary';
import { api } from './api';
import { getDeviceId } from './deviceId';

export async function fetchPlatformSummary(
  taskId: string,
): Promise<PlatformSummaryResponse> {
  if (USE_MOCK_API) {
    return mockFetchPlatformSummary(taskId);
  }
  const deviceId = await getDeviceId();
  const { data } = await api.get<PlatformSummaryResponse>(PLATFORM_SUMMARY_PATH, {
    params: { taskId, deviceId },
  });
  return data;
}
