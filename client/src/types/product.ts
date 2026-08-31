import type { NlSearchTag } from './filter';
import type { SmartCardAction } from './smartCard';
import type { ProductAttributes } from './recognize';

export interface ProductFilters {
  maxPrice?: number;
  minPrice?: number;
  color?: string;
  brand?: string;
  storage?: string;
  minRating?: number;
  excludeBrands?: string[];
  keyword?: string;
  shop?: string;
  platformInclude?: string[];
}

export type SortType =
  | 'recommend'
  | 'price_asc'
  | 'sales'
  | 'rating'
  | 'near_history_low';

/** 排序方向：desc 大到小（默认），asc 从小到大 */
export type SortOrder = 'desc' | 'asc';

export interface ProductItem {
  id: string;
  /** 外部 SPU id（如 train_0），同款多平台多行共享 */
  spuId?: string;
  title: string;
  /** 商品描述，详情页标题下副标题 */
  description?: string;
  categoryL1?: string;
  categoryL2?: string;
  categoryL3?: string;
  brand?: string;
  isSecondhand?: boolean;
  imageUrl: string;
  /** 商品图集，缺省时使用 imageUrl */
  imageUrls?: string[];
  price: number;
  originalPrice?: number;
  /** 平台 key（API 过滤），如 jd / tmall */
  platformKey?: string;
  platform: string;
  shopType: string;
  tags: string[];
  sales?: number;
  rating?: number;
  historyLowPrice?: number;
  /** 进店 / 商品详情外链（京东等） */
  url?: string;
}

/** 比价洞察总结状态，接入大模型后由服务端驱动 */
export type PriceInsightSummaryStatus = 'ready' | 'loading' | 'unavailable';

export interface ProductListStats {
  minPrice: number;
  avgPrice: number;
  maxSpread?: number;
  lowestPlatform?: string;
  /** 大模型生成的自然语言总结，缺省时前端用统计数据生成占位文案 */
  summary?: string;
  /** 可选要点，用于展示 1–3 条精炼结论 */
  highlights?: string[];
  summaryStatus?: PriceInsightSummaryStatus;
}

export interface ProductListResponse {
  items: ProductItem[];
  stats: ProductListStats;
  total: number;
  page: number;
  hasMore: boolean;
}

export interface FetchProductsParams {
  taskId: string;
  page?: number;
  pageSize?: number;
  sort?: SortType;
  /** 默认 desc（大到小） */
  sortOrder?: SortOrder;
  filters?: ProductFilters;
  cardAction?: SmartCardAction;
  attributes?: ProductAttributes;
  /** 平台 key，进入平台商品层时传入（单平台，兼容旧版） */
  platform?: string;
  /** 多平台 key，优先于 platform */
  platforms?: string[];
  /** NL 补充查询（不覆盖识图 query_item） */
  supplementJson?: Record<string, unknown>;
  /** NL 条件标签 */
  nlTags?: NlSearchTag[];
  /** 是否触发多路召回 */
  triggerRecall?: boolean;
}
