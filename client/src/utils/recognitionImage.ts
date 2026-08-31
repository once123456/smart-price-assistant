import { API_BASE_URL } from '../constants/config';
import type { RecognizeResult } from '../types/recognize';

/** 将识图结果中的 imageUrl 转为可加载的完整地址 */
export function resolveRecognitionImageUrl(imageUrl?: string | null): string {
  const raw = (imageUrl || '').trim();
  if (!raw) return '';
  if (raw.startsWith('http://') || raw.startsWith('https://') || raw.startsWith('file://')) {
    return raw;
  }
  if (raw.startsWith('/')) {
    const base = API_BASE_URL.replace(/\/$/, '');
    return `${base}${raw}`;
  }
  return raw;
}

/**
 * 列表/结果页展示图：优先用户本地原图（拍照或框选后的 file://），
 * 本地 URI 失效时再回退服务端 imageUrl（多为处理图，仅作兜底）。
 */
export function pickHistoryImageUri(
  recognition: RecognizeResult | undefined,
  localUri: string,
): string {
  const local = (localUri || '').trim();
  if (local) return local;
  return resolveRecognitionImageUrl(recognition?.imageUrl);
}
