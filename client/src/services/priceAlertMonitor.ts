import AsyncStorage from '@react-native-async-storage/async-storage';
import { FOLLOW_CHECK_PATH, USE_MOCK_API } from '../constants/config';
import type { FollowCheckResponse, PriceDropHit } from '../types/follow';
import { api } from './api';
import { resolveDeviceId } from './follow';
import { presentPriceDropAlert } from './notifications';

const LAST_CHECK_KEY = '@price_alert_last_check';
const CHECK_INTERVAL_MS = 15 * 60 * 1000;

async function shouldSkipThrottle(force: boolean): Promise<boolean> {
  if (force) {
    return false;
  }
  const raw = await AsyncStorage.getItem(LAST_CHECK_KEY);
  if (!raw) {
    return false;
  }
  const last = Number(raw);
  if (!Number.isFinite(last)) {
    return false;
  }
  return Date.now() - last < CHECK_INTERVAL_MS;
}

async function markChecked(): Promise<void> {
  await AsyncStorage.setItem(LAST_CHECK_KEY, String(Date.now()));
}

export async function checkFollowPriceAlerts(
  deviceId?: string,
): Promise<FollowCheckResponse> {
  const dev = await resolveDeviceId(deviceId);
  if (USE_MOCK_API) {
    return { checked: 0, triggered: [] };
  }
  const { data } = await api.post<FollowCheckResponse>(FOLLOW_CHECK_PATH, {
    deviceId: dev,
  });
  return data;
}

export async function runPriceAlertCheck(options?: {
  force?: boolean;
}): Promise<PriceDropHit[]> {
  if (await shouldSkipThrottle(Boolean(options?.force))) {
    return [];
  }

  try {
    const result = await checkFollowPriceAlerts();
    await markChecked();

    const hits = result.triggered ?? [];
    for (const hit of hits) {
      await presentPriceDropAlert(hit);
    }
    return hits;
  } catch {
    return [];
  }
}
