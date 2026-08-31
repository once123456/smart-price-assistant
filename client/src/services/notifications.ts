import AsyncStorage from '@react-native-async-storage/async-storage';
import Constants, { ExecutionEnvironment } from 'expo-constants';
import * as Device from 'expo-device';
import { Platform } from 'react-native';
import { emitInAppNotification } from './notificationBridge';
import type { PriceDropHit } from '../types/follow';
import type { PriceAlertSubscription } from '../types/notification';

const ALERTS_KEY = '@price_alerts';
const IN_APP_NOTIFICATION_CONSENT_KEY = '@notification_in_app_consent';

/** Expo Go 无法使用远程推送；本地通知在 Android 上也可能不可用 */
export const isExpoGo =
  Constants.executionEnvironment === ExecutionEnvironment.StoreClient;

async function hasInAppNotificationConsent(): Promise<boolean> {
  const raw = await AsyncStorage.getItem(IN_APP_NOTIFICATION_CONSENT_KEY);
  return raw === 'true';
}

async function setInAppNotificationConsent(enabled: boolean): Promise<void> {
  if (enabled) {
    await AsyncStorage.setItem(IN_APP_NOTIFICATION_CONSENT_KEY, 'true');
    return;
  }
  await AsyncStorage.removeItem(IN_APP_NOTIFICATION_CONSENT_KEY);
}

/** 无系统通知模块时（如 Expo Go）走应用内提醒，需用户确认后视为已授权 */
async function grantInAppNotificationFallback(): Promise<boolean> {
  if (!isExpoGo && Device.isDevice) {
    return false;
  }
  await setInAppNotificationConsent(true);
  return true;
}

const scheduledTimers = new Map<string, ReturnType<typeof setTimeout>>();
let nativeModuleReady = false;

async function loadAlerts(): Promise<PriceAlertSubscription[]> {
  const raw = await AsyncStorage.getItem(ALERTS_KEY);
  if (!raw) return [];
  try {
    return JSON.parse(raw) as PriceAlertSubscription[];
  } catch {
    return [];
  }
}

async function saveAlerts(alerts: PriceAlertSubscription[]): Promise<void> {
  await AsyncStorage.setItem(ALERTS_KEY, JSON.stringify(alerts));
}

function clearScheduledTimer(id: string): void {
  const t = scheduledTimers.get(id);
  if (t) {
    clearTimeout(t);
    scheduledTimers.delete(id);
  }
}

function scheduleInAppAlert(
  id: string,
  title: string,
  body: string,
  delayMs: number,
): void {
  clearScheduledTimer(id);
  const timer = setTimeout(() => {
    scheduledTimers.delete(id);
    emitInAppNotification(title, body);
  }, delayMs);
  scheduledTimers.set(id, timer);
}

type ExpoNotifications = typeof import('expo-notifications');

async function getNativeNotifications(): Promise<ExpoNotifications | null> {
  if (isExpoGo) {
    return null;
  }
  try {
    const Notifications = await import('expo-notifications');
    Notifications.setNotificationHandler({
      handleNotification: async () => ({
        shouldShowAlert: true,
        shouldPlaySound: true,
        shouldSetBadge: false,
        shouldShowBanner: true,
        shouldShowList: true,
      }),
    });
    if (isExpoGo) {
      await Notifications.setAutoServerRegistrationEnabledAsync(false).catch(
        () => undefined,
      );
    }
    nativeModuleReady = true;
    return Notifications;
  } catch {
    return null;
  }
}

/** 独立安装的 App（Development Build / APK）可使用系统通知栏 */
export function usesSystemNotifications(): boolean {
  return !isExpoGo || nativeModuleReady;
}

export function getNotificationModeLabel(): string {
  if (!isExpoGo) return '系统通知';
  return '应用内提醒';
}

export async function requestNotificationPermission(): Promise<boolean> {
  if (!Device.isDevice && !isExpoGo) {
    return false;
  }

  const Notifications = await getNativeNotifications();
  if (!Notifications) {
    return grantInAppNotificationFallback();
  }

  const { status: existing } = await Notifications.getPermissionsAsync();
  let finalStatus = existing;
  if (existing !== 'granted') {
    const { status } = await Notifications.requestPermissionsAsync();
    finalStatus = status;
  }

  if (finalStatus !== 'granted') {
    return false;
  }

  if (Platform.OS === 'android') {
    await Notifications.setNotificationChannelAsync('price-alerts', {
      name: '降价提醒',
      importance: Notifications.AndroidImportance.HIGH,
      vibrationPattern: [0, 250, 250, 250],
    });
  }

  return true;
}

export async function getPermissionStatus(): Promise<
  'granted' | 'denied' | 'undetermined'
> {
  const Notifications = await getNativeNotifications();
  if (!Notifications) {
    if (await hasInAppNotificationConsent()) {
      return 'granted';
    }
    return 'undetermined';
  }
  const { status } = await Notifications.getPermissionsAsync();
  if (status === 'granted') {
    return 'granted';
  }
  if (status === 'denied') {
    return 'denied';
  }
  return 'undetermined';
}

export async function getPriceAlerts(): Promise<PriceAlertSubscription[]> {
  return loadAlerts();
}

export async function isPriceAlertEnabled(productId: string): Promise<boolean> {
  const alerts = await loadAlerts();
  return alerts.some((a) => a.productId === productId);
}

async function scheduleSystemNotification(
  id: string | undefined,
  title: string,
  body: string,
  seconds: number,
  data?: Record<string, unknown>,
): Promise<boolean> {
  const Notifications = await getNativeNotifications();
  if (!Notifications) return false;

  try {
    if (id) {
      await Notifications.cancelScheduledNotificationAsync(id).catch(
        () => undefined,
      );
    }
    await Notifications.scheduleNotificationAsync({
      identifier: id,
      content: {
        title,
        body,
        data,
        sound: true,
      },
      trigger: {
        type: Notifications.SchedulableTriggerInputTypes.TIME_INTERVAL,
        seconds: Math.max(1, seconds),
        repeats: false,
        channelId: Platform.OS === 'android' ? 'price-alerts' : undefined,
      },
    });
    return true;
  } catch {
    return false;
  }
}

export async function presentPriceDropAlert(hit: PriceDropHit): Promise<void> {
  const title = '降价提醒';
  const name = hit.title?.trim() || '关注的商品';
  const body = `「${name}」已降至 ¥${hit.currentPrice}，低于目标价 ¥${hit.targetPrice}`;
  const data = {
    type: 'price_drop',
    followId: hit.followId,
    productId: hit.productId ?? '',
    taskId: hit.taskId ?? '',
    spuId: hit.spuId,
    scope: hit.scope,
    title: name,
    currentPrice: hit.currentPrice,
    targetPrice: hit.targetPrice,
  };

  const Notifications = await getNativeNotifications();
  if (Notifications) {
    const { status } = await Notifications.getPermissionsAsync();
    if (status === 'granted') {
      try {
        await Notifications.presentNotificationAsync({
          content: {
            title,
            body,
            data,
            sound: true,
          },
        });
        return;
      } catch {
        // fall through to in-app
      }
    }
  }

  emitInAppNotification(title, body);
}

/** 发送一条测试通知，用于验证系统通知栏 / 应用内提醒是否正常 */
export async function sendTestNotification(): Promise<{
  ok: boolean;
  viaSystem: boolean;
}> {
  const granted = await requestNotificationPermission();
  if (!granted) {
    return { ok: false, viaSystem: false };
  }

  const title = '测试通知';
  const body = '降价提醒通道正常，这是来自智能识物的测试消息。';

  const Notifications = await getNativeNotifications();
  if (Notifications) {
    const { status } = await Notifications.getPermissionsAsync();
    if (status === 'granted') {
      try {
        await Notifications.presentNotificationAsync({
          content: {
            title,
            body,
            data: { type: 'test' },
            sound: true,
          },
        });
        return { ok: true, viaSystem: true };
      } catch {
        // fall through to in-app
      }
    }
  }

  emitInAppNotification(title, body);
  return { ok: true, viaSystem: false };
}

/** @deprecated 请使用 follow API + runPriceAlertCheck */
export async function enablePriceAlert(
  sub: Omit<PriceAlertSubscription, 'createdAt'>,
): Promise<{ ok: boolean; viaSystem: boolean }> {
  const granted = await requestNotificationPermission();
  if (!granted) return { ok: false, viaSystem: false };

  const alerts = await loadAlerts();
  const filtered = alerts.filter((a) => a.productId !== sub.productId);
  const entry: PriceAlertSubscription = {
    ...sub,
    createdAt: new Date().toISOString(),
  };
  filtered.push(entry);
  await saveAlerts(filtered);

  const title = '降价提醒';
  const body = `「${sub.title}」已接近目标价 ¥${sub.targetPrice}，当前 ¥${sub.currentPrice}，去看看吧`;

  const viaSystem = await scheduleSystemNotification(
    sub.productId,
    title,
    body,
    15,
    { productId: sub.productId, type: 'price_alert' },
  );

  if (!viaSystem) {
    scheduleInAppAlert(sub.productId, title, body, 15_000);
  } else {
    clearScheduledTimer(sub.productId);
  }

  return { ok: true, viaSystem };
}

export async function disablePriceAlert(productId: string): Promise<void> {
  const alerts = await loadAlerts();
  await saveAlerts(alerts.filter((a) => a.productId !== productId));
  clearScheduledTimer(productId);

  const Notifications = await getNativeNotifications();
  if (!Notifications) return;
  await Notifications.cancelScheduledNotificationAsync(productId).catch(
    () => undefined,
  );
}

