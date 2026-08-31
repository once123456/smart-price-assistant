import type { ProductFilters } from './product';

export type { ProductFilters };

export type NlTagType =
  | 'hard_filter'
  | 'soft_preference'
  | 'attribute_recall'
  | 'sort_only';

export interface NlSearchTag {
  id: string;
  label: string;
  type: NlTagType;
  payload?: Record<string, unknown>;
}

export interface RecallExpansion {
  keywordPaths?: string[];
  categoryPaths?: string[];
  ruleTags?: string[];
}

export type NlIntent =
  | 'hard_filter'
  | 'soft_preference'
  | 'attribute_recall'
  | 'mixed'
  | 'sort_only';

export interface NlFilterResponse {
  filters: ProductFilters;
  sortBy?: string;
  interpretation?: string;
  /** @deprecated 使用 interpretation */
  explanation?: string;
  intent?: NlIntent;
  tag?: NlSearchTag;
  tags?: NlSearchTag[];
  supplementJson?: Record<string, unknown>;
  preferences?: Record<string, number>;
  recallExpansion?: RecallExpansion;
  triggerRecall?: boolean;
  updates?: Record<string, unknown>;
  persisted?: boolean;
  searchKey?: string;
}
