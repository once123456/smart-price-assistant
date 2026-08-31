export type SmartCardActionType =
  | 'lowest_price'
  | 'official_only'
  | 'similar_style'
  | 'price_trend'
  | 'precise_filter'
  | 'hot_sales';

export interface SmartCardAction {
  type: SmartCardActionType;
  params?: Record<string, string | number | boolean>;
}

export interface SmartCard {
  id: string;
  title: string;
  subtitle?: string;
  icon?: string;
  action: SmartCardAction;
}
