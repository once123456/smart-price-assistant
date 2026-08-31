export type RecognitionLoadingStageKey =
  | 'analyze_image'
  | 'detect_attributes'
  | 'structure_result';

export interface RecognitionLoadingStage {
  key: RecognitionLoadingStageKey;
  label: string;
  hint: string;
  dwellMs?: number;
}

export const RECOGNITION_LOADING_STAGES: readonly RecognitionLoadingStage[] = [
  {
    key: 'analyze_image',
    label: '分析商品图像',
    hint: 'AI 正在理解画面主体',
    dwellMs: 9800,
  },
  {
    key: 'detect_attributes',
    label: '识别品牌与类目',
    hint: '提取颜色、规格等属性',
    dwellMs: 8500,
  },
  {
    key: 'structure_result',
    label: '生成商品描述',
    hint: '整理标题与搜索关键词',
    dwellMs: 5500,
  },
] as const;
