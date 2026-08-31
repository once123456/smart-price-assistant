import type { ProductItem } from './product';

export type RecommendBadge = 'for_you' | 'low_price' | 'hot' | 'high_rating';

export interface PersonalizedRankItem {
  rank: number;
  item: ProductItem;
  /** 推荐理由，后续可由大模型生成 */
  reason: string;
  badge?: RecommendBadge;
}

export interface PersonalizedRankResponse {
  title: string;
  subtitle?: string;
  items: PersonalizedRankItem[];
  /** 是否基于用户历史识别记录生成 */
  basedOnHistory: boolean;
}
