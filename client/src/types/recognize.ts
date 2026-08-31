export interface ProductAttributes {
  /** 商品英文标题（豆包输出，必填） */
  productTitle: string;
  categoryL1: string;
  categoryL2: string;
  categoryL3: string;
  brand: string;
  color: string;
  style: string;
  scene: string;
  spec: string;
  material?: string;
  /** 用户自填描述（可为空字符串） */
  description?: string;
}

export interface RecognizeResult extends ProductAttributes {
  taskId: string;
  imageUrl: string;
  confidence?: number;
}

export type AttributeUpdatePayload = Partial<ProductAttributes>;
