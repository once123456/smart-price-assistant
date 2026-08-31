import AsyncStorage from '@react-native-async-storage/async-storage';
import {
  FOLLOW_LIST_PATH,
  FOLLOW_PATH,
  FOLLOW_REMOVE_PATH,
  FOLLOW_STATUS_PATH,
  USE_MOCK_API,
} from '../constants/config';
import type {
  FollowListResponse,
  FollowRemoveQuery,
  FollowStatusResponse,
  FollowScope,
  FollowUpsertPayload,
  PriceFollow,
} from '../types/follow';
import type { ProductItem } from '../types/product';
import { api } from './api';
import { getDeviceId } from './deviceId';

const FOLLOW_CACHE_KEY = '@follow_cache';

let mockFollows: PriceFollow[] = [];
let mockNextId = 1;

const JD_PRODUCT_ID = /^jd-\d+$/i;

/** 真实外部 SPU（如 train_142）；无则返回空串，由服务端用 productId 解析。 */
export function resolveSpuId(item: Pick<ProductItem, 'id' | 'spuId'>): string {
  const explicit = item.spuId?.trim();
  if (explicit && !JD_PRODUCT_ID.test(explicit)) {
    return explicit;
  }
  return '';
}

export function parseSkuId(productId: string): number | null {
  const m = productId.match(/^jd-(\d+)$/i);
  if (!m) return null;
  const pk = parseInt(m[1], 10);
  return Number.isFinite(pk) ? pk : null;
}

/** 有真实 spuId 时默认 SPU 级；旧商品仅 jd-{pk} 时强制 SKU 级。 */
export function resolveFollowContext(item: ProductItem): {
  spuId: string;
  defaultScope: FollowScope;
} {
  const spuId = resolveSpuId(item);
  return {
    spuId,
    defaultScope: spuId ? 'spu' : 'sku',
  };
}

export function computeTargetPrice(
  lowestPrice: number,
  fallbackPrice?: number,
): number {
  const base = lowestPrice > 0 ? lowestPrice : (fallbackPrice ?? 0);
  return Math.round(base * 0.98);
}

function upsertMockFollow(payload: FollowUpsertPayload): PriceFollow {
  const scope = payload.scope ?? 'spu';
  const skuId = scope === 'spu' ? null : (payload.skuId ?? null);
  const idx = mockFollows.findIndex(
    (f) =>
      f.deviceId === payload.deviceId &&
      f.spuId === payload.spuId &&
      f.scope === scope &&
      (f.skuId ?? null) === skuId,
  );
  const now = new Date().toISOString();
  const record: PriceFollow = {
    id: idx >= 0 ? mockFollows[idx].id : mockNextId++,
    deviceId: payload.deviceId,
    spuId: payload.spuId,
    scope,
    skuId,
    shopName: payload.shopName ?? null,
    platform: payload.platform ?? null,
    productId: payload.productId ?? null,
    taskId: payload.taskId ?? null,
    title: payload.title ?? null,
    targetPrice: payload.targetPrice ?? null,
    anchorPrice: payload.anchorPrice ?? 0,
    isActive: true,
    createdAt: idx >= 0 ? mockFollows[idx].createdAt : now,
    updatedAt: now,
  };
  if (idx >= 0) {
    mockFollows[idx] = record;
  } else {
    mockFollows.push(record);
  }
  return record;
}

export async function cacheFollowList(items: PriceFollow[]): Promise<void> {
  await AsyncStorage.setItem(FOLLOW_CACHE_KEY, JSON.stringify(items));
}

export async function getCachedFollowList(): Promise<PriceFollow[]> {
  const raw = await AsyncStorage.getItem(FOLLOW_CACHE_KEY);
  if (!raw) return [];
  try {
    return JSON.parse(raw) as PriceFollow[];
  } catch {
    return [];
  }
}

export async function resolveDeviceId(explicit?: string): Promise<string> {
  const trimmed = explicit?.trim();
  if (trimmed) {
    return trimmed;
  }
  return getDeviceId();
}

export async function upsertFollow(
  payload: Omit<FollowUpsertPayload, 'deviceId'> & { deviceId?: string },
): Promise<PriceFollow> {
  const deviceId = await resolveDeviceId(payload.deviceId);
  const body: FollowUpsertPayload = { ...payload, deviceId };

  if (USE_MOCK_API) {
    const result = upsertMockFollow(body);
    await cacheFollowList(mockFollows);
    return result;
  }

  const { data } = await api.post<PriceFollow>(FOLLOW_PATH, body);
  return data;
}

export async function removeFollow(
  query: Omit<FollowRemoveQuery, 'deviceId'> & { deviceId?: string },
): Promise<boolean> {
  const deviceId = await resolveDeviceId(query.deviceId);
  const body = { ...query, deviceId };

  if (USE_MOCK_API) {
    const scope = body.scope ?? 'spu';
    const skuId = scope === 'spu' ? null : (body.skuId ?? null);
    const before = mockFollows.length;
    mockFollows = mockFollows.filter(
      (f) =>
        !(
          f.deviceId === deviceId &&
          f.spuId === body.spuId &&
          f.scope === scope &&
          (f.skuId ?? null) === skuId
        ),
    );
    await cacheFollowList(mockFollows);
    return mockFollows.length < before;
  }

  const { data } = await api.post<{ ok: boolean }>(FOLLOW_REMOVE_PATH, body);
  return data.ok;
}

/** 按默认 scope 与备用 scope 查找当前商品的有效降价提醒。 */
export function followToProductItem(follow: PriceFollow): ProductItem {
  return {
    id: follow.productId ?? (follow.skuId != null ? `jd-${follow.skuId}` : follow.spuId),
    spuId: follow.spuId,
    title: follow.title ?? '商品',
    imageUrl: '',
    price: follow.anchorPrice,
    platform: follow.platform ?? '',
    shopType: follow.shopName ?? '',
    tags: [],
  };
}

export async function resolveActiveFollowForProduct(
  item: ProductItem,
): Promise<PriceFollow | null> {
  const { spuId, defaultScope } = resolveFollowContext(item);
  const scopes: FollowScope[] =
    defaultScope === 'spu' ? ['spu', 'sku'] : ['sku', 'spu'];

  for (const scope of scopes) {
    const status = await getFollowStatus({
      spuId,
      scope,
      skuId: scope === 'sku' ? parseSkuId(item.id) : null,
      productId: item.id,
    });
    if (status.following && status.follow) {
      return status.follow;
    }
  }
  return null;
}

export async function getFollowStatus(query: {
  spuId: string;
  scope?: FollowScope;
  skuId?: number | null;
  shopName?: string | null;
  platform?: string | null;
  productId?: string;
  deviceId?: string;
}): Promise<FollowStatusResponse> {
  const deviceId = await resolveDeviceId(query.deviceId);

  if (USE_MOCK_API) {
    const scope = query.scope ?? 'spu';
    const skuId = scope === 'spu' ? null : (query.skuId ?? null);
    const follow =
      mockFollows.find(
        (f) =>
          f.deviceId === deviceId &&
          f.spuId === query.spuId &&
          f.scope === scope &&
          (f.skuId ?? null) === skuId,
      ) ?? null;
    return { following: follow !== null, follow };
  }

  const { data } = await api.get<FollowStatusResponse>(FOLLOW_STATUS_PATH, {
    params: {
      deviceId,
      spuId: query.spuId,
      scope: query.scope ?? 'spu',
      skuId: query.skuId ?? undefined,
      shopName: query.shopName ?? undefined,
      platform: query.platform ?? undefined,
      productId: query.productId ?? undefined,
    },
  });
  return data;
}

export async function listFollows(scope?: FollowScope): Promise<FollowListResponse> {
  const deviceId = await getDeviceId();

  if (USE_MOCK_API) {
    const items = scope
      ? mockFollows.filter((f) => f.scope === scope)
      : [...mockFollows];
    return { items, total: items.length };
  }

  try {
    const { data } = await api.get<FollowListResponse>(FOLLOW_LIST_PATH, {
      params: { deviceId, scope: scope ?? undefined },
    });
    await cacheFollowList(data.items);
    return data;
  } catch {
    const cached = await getCachedFollowList();
    const items = scope ? cached.filter((f) => f.scope === scope) : cached;
    return { items, total: items.length };
  }
}
