/** 与 server/compare/utils/timing.py METRIC_LABELS 对齐的平台选择加载阶段 */
export type PlatformLoadingStageKey =
  | 'recall_init'
  | 'recall_engine'
  | 'platform_commerce'
  | 'platform_llm_enrich';

export interface PlatformLoadingStage {
  key: PlatformLoadingStageKey;
  label: string;
  hint: string;
}

export const PLATFORM_LOADING_STAGES: readonly PlatformLoadingStage[] = [
  { key: 'recall_init', label: '初始化向量引擎', hint: '首次加载模型较慢' },
  { key: 'recall_engine', label: '检索相似商品', hint: '匹配同款与近似款' },
  { key: 'platform_commerce', label: '比对跨平台优惠', hint: '计算券后到手价' },
  { key: 'platform_llm_enrich', label: 'AI 分析平台建议', hint: '生成选购说明' },
] as const;
