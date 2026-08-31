/** 应用内提醒回调（Expo Go 降级用，由 ToastProvider 注册） */
type InAppNotifyHandler = (title: string, body: string) => void;

let handler: InAppNotifyHandler | null = null;

export function registerInAppNotificationHandler(fn: InAppNotifyHandler): void {
  handler = fn;
}

export function unregisterInAppNotificationHandler(): void {
  handler = null;
}

export function emitInAppNotification(title: string, body: string): void {
  handler?.(title, body);
}
