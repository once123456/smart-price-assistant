export interface PriceAlertSubscription {
  productId: string;
  title: string;
  targetPrice: number;
  currentPrice: number;
  platform?: string;
  createdAt: string;
}
