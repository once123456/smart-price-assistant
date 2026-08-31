export type FollowScope = 'spu' | 'sku' | 'shop';

export interface PriceFollow {
  id: number;
  deviceId: string;
  spuId: string;
  scope: FollowScope;
  skuId: number | null;
  shopName: string | null;
  platform: string | null;
  productId: string | null;
  taskId: string | null;
  title: string | null;
  targetPrice: number | null;
  anchorPrice: number;
  isActive: boolean;
  createdAt: string;
  updatedAt: string;
}

export interface FollowUpsertPayload {
  deviceId: string;
  spuId: string;
  scope?: FollowScope;
  skuId?: number | null;
  shopName?: string | null;
  platform?: string | null;
  productId?: string;
  taskId?: string;
  title?: string;
  targetPrice?: number;
  anchorPrice?: number;
}

export interface FollowStatusResponse {
  following: boolean;
  follow: PriceFollow | null;
}

export interface FollowListResponse {
  items: PriceFollow[];
  total: number;
}

export interface PriceDropHit {
  followId: number;
  title?: string | null;
  productId?: string | null;
  taskId?: string | null;
  spuId: string;
  scope: FollowScope;
  targetPrice: number;
  currentPrice: number;
}

export interface FollowCheckResponse {
  checked: number;
  triggered: PriceDropHit[];
}

export interface FollowRemoveQuery {
  deviceId: string;
  spuId: string;
  scope?: FollowScope;
  skuId?: number | null;
  shopName?: string | null;
  platform?: string | null;
  productId?: string;
}
