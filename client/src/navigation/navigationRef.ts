import { createNavigationContainerRef } from '@react-navigation/native';
import type { RootStackParamList } from './types';

export const navigationRef = createNavigationContainerRef<RootStackParamList>();

export function navigatePriceDropFromNotification(
  data: Record<string, unknown> | undefined,
): void {
  if (!data || data.type !== 'price_drop' || !navigationRef.isReady()) {
    return;
  }

  const productId = String(data.productId ?? '').trim();
  const taskId = String(data.taskId ?? 'detail').trim() || 'detail';

  if (!productId) {
    navigationRef.navigate('MainTabs', { screen: 'PriceAlertTab' });
    return;
  }

  navigationRef.navigate('ProductDetail', {
    taskId,
    item: {
      id: productId,
      spuId: String(data.spuId ?? ''),
      title: String(data.title ?? '商品'),
      imageUrl: '',
      price: Number(data.currentPrice) || 0,
      platform: '',
      shopType: '',
      tags: [],
    },
  });
}
