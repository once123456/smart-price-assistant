export interface PricePoint {
  date: string;
  price: number;
}

export interface PriceTrendResponse {
  productId?: string;
  title: string;
  currentPrice: number;
  lowestPrice: number;
  lowestPriceDaysAgo: number;
  points: PricePoint[];
  /** 价格预测虚线（可选，服务端 ENABLE_PRICE_FORECAST 时返回） */
  forecastPoints?: PricePoint[];
}
