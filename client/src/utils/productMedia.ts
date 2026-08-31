import { Alert, Linking } from 'react-native';

/** 外链图片防盗链请求头 */
export function getProductImageHeaders(uri: string): Record<string, string> | undefined {
  const u = uri.toLowerCase();
  if (u.includes('360buyimg.com') || u.includes('jd.com')) {
    return {
      Referer: 'https://www.jd.com/',
      'User-Agent': 'Mozilla/5.0',
    };
  }
  if (u.includes('suning.com')) {
    return { Referer: 'https://www.suning.com/' };
  }
  return undefined;
}

export async function openShopUrl(url?: string | null): Promise<void> {
  const target = (url || '').trim();
  if (!target) {
    Alert.alert('暂无法进店', '该商品暂无店铺链接');
    return;
  }
  try {
    const can = await Linking.canOpenURL(target);
    if (!can) {
      Alert.alert('无法打开链接', target);
      return;
    }
    await Linking.openURL(target);
  } catch {
    Alert.alert('打开失败', '请稍后重试');
  }
}
