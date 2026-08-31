import type { RecognizeResult } from './recognize';
import type { SmartCard } from './smartCard';

export interface MobileResultMeta {
  visionProvider?: string;
  alignmentProvider?: string;
  nlProvider?: string;
  generatedAt?: string;
}

export interface MobileResultBundle {
  taskId: string;
  status: string;
  version: number;
  recognition: RecognizeResult;
  cards: SmartCard[];
  _meta?: MobileResultMeta;
}
