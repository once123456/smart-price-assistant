export interface PlatformSummary {
  platformKey: string;
  platformLabel: string;
  rank: number;
  score: number;
  recommendReason: string;
  recallCount: number;
  highConfidenceCount: number;
  minPrice: number;
  avgPrice: number;
  priceBand: string;
  priceRank: number;
  hasCoupon: boolean;
  maxSavings: number;
  discountTags: string[];
  tags: string[];
}

export interface PromotionOption {
  promotion_key: string;
  promotion_id: number;
  promotion_model: string;
  title: string;
  discount_amount: number;
  threshold_amount: number | null;
  is_stackable: boolean;
  is_claim_required: boolean;
  effective_status: string;
  claimed: boolean;
  opted_out: boolean;
  usable: boolean;
  blocked_reason?: string;
  required_action?: string;
}

export interface PlatformOffer {
  platform_key: string;
  platform_label: string;
  product_id: string;
  list_price: number;
  coupon_price: number | null;
  final_reachable_price: number | null;
  reachable: boolean;
  best_promotion_titles: string[];
  blocked_reasons: string[];
  required_actions: string[];
  shop_name: string;
  promotions: PromotionOption[];
}

export interface PlatformAiDecision {
  recommended_platform: string;
  summary: string;
  why: string[];
  warnings?: string[];
}

export interface BestOfferSummary {
  recommended_platform: string;
  best_theoretical_price: number;
  best_reachable_price: number;
  comparison: Array<{
    platform: string;
    final_price: number;
    theoretical_price: number;
    reachable: boolean;
    reason?: string;
  }>;
}

export interface PlatformSummaryResponse {
  taskId: string;
  totalSkuCount: number;
  platforms: PlatformSummary[];
  recommendedPlatformKey: string;
  aiDecision?: PlatformAiDecision;
  bestOfferSummary?: BestOfferSummary;
  platformOffers?: PlatformOffer[];
}
