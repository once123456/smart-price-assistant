export type PurchaseDecisionType = 'buy_now' | 'wait' | 'switch_platform';

export interface PurchaseStep {
  order: number;
  title: string;
  detail: string;
}

export interface PlatformComparisonItem {
  platform: string;
  final_price: number;
  theoretical_price: number;
  reachable: boolean;
  reason?: string;
}

export interface BestOfferSummary {
  recommended_platform: string;
  best_theoretical_price: number;
  best_reachable_price: number;
  comparison: PlatformComparisonItem[];
}

export interface PurchaseDecision {
  decision: PurchaseDecisionType;
  recommended_platform: string;
  summary: string;
  why: string[];
  steps: PurchaseStep[];
  warnings?: string[];
}

export interface PurchaseDecisionResponse {
  productId: string;
  source?: string;
  bestOfferSummary: BestOfferSummary;
  decision: PurchaseDecision;
}
