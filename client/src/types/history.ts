import type { ProductAttributes, RecognizeResult } from './recognize';
import type { SmartCard } from './smartCard';

export interface HistoryRecord {
  id: string;
  taskId: string;
  imageUri: string;
  summary: string;
  attributes: ProductAttributes;
  createdAt: number;
  /** 完整识别结果，用于历史回看时免重复识别 */
  recognition?: RecognizeResult;
  cards?: SmartCard[];
  bundleVersion?: number;
}
