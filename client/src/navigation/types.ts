import type { NavigatorScreenParams } from '@react-navigation/native';
import type { ProductAttributes } from '../types/recognize';
import type { ProductItem, SortType } from '../types/product';
import type { SmartCardAction } from '../types/smartCard';
import type { ProductFilters } from '../types/filter';
import type { FollowUpsertPayload, PriceFollow } from '../types/follow';
import type { PriceTrendResponse } from '../types/priceTrend';

export type PreviewParams = {
  uri: string;
  source: 'camera' | 'gallery';
};

export type MainTabParamList = {
  Home: undefined;
  PriceAlertTab: undefined;
  /** 仅占位，实际打开 Stack 相机页 */
  CameraTab: undefined;
  Profile: undefined;
};

export type RootStackParamList = {
  MainTabs: NavigatorScreenParams<MainTabParamList>;
  Camera: undefined;
  Preview: PreviewParams;
  RecognitionResult: { taskId: string; imageUri: string };
  PlatformSelect: {
    taskId: string;
    cardAction?: SmartCardAction;
    attributes?: ProductAttributes;
    filters?: import('../types/filter').ProductFilters;
  };
  ProductList: {
    taskId: string;
    cardAction?: SmartCardAction;
    attributes?: ProductAttributes;
    initialSort?: SortType;
    filters?: ProductFilters;
    /** @deprecated 单平台，请用 platforms */
    platform?: string;
    platformLabel?: string;
    platforms?: string[];
    platformLabels?: string[];
  };
  ProductDetail: { item: ProductItem; taskId?: string };
  PriceAlertSettings: {
    item: ProductItem;
    taskId: string;
    trend: PriceTrendResponse | null;
    draft?: Partial<FollowUpsertPayload>;
    existingFollow?: PriceFollow | null;
  };
  PriceTrend: { taskId: string; productId?: string; title?: string };
};

declare global {
  namespace ReactNavigation {
    interface RootParamList extends RootStackParamList {}
  }
}
