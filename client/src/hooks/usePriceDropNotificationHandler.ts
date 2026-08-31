import { useEffect } from 'react';
import { isExpoGo } from '../services/notifications';
import { navigatePriceDropFromNotification } from '../navigation/navigationRef';

/** 注册系统通知点击 → 跳转商品详情或降价提醒 Tab。 */
export function usePriceDropNotificationHandler(): void {
  useEffect(() => {
    let subscription: { remove: () => void } | undefined;

    void (async () => {
      if (isExpoGo) {
        return;
      }
      try {
        const Notifications = await import('expo-notifications');
        subscription = Notifications.addNotificationResponseReceivedListener(
          (response) => {
            const data = response.notification.request.content.data as
              | Record<string, unknown>
              | undefined;
            navigatePriceDropFromNotification(data);
          },
        );
      } catch {
        // 无原生通知模块
      }
    })();

    return () => subscription?.remove();
  }, []);
}
