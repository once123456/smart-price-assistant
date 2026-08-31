import { NL_FILTER_PATH, NL_SESSION_PATH, USE_MOCK_API } from '../constants/config';
import { mockParseNaturalLanguage } from '../mocks/llmFilter';
import type { NlFilterResponse, NlSearchTag } from '../types/filter';
import { api } from './api';

export interface ParseNaturalLanguageOptions {
  existingTags?: NlSearchTag[];
  existingSupplement?: Record<string, unknown>;
}

export async function parseNaturalLanguage(
  query: string,
  taskId: string,
  options?: ParseNaturalLanguageOptions,
): Promise<NlFilterResponse> {
  if (USE_MOCK_API) {
    return mockParseNaturalLanguage(query, taskId, options);
  }
  const { data } = await api.post<NlFilterResponse>(NL_FILTER_PATH, {
    query,
    taskId,
    existingTags: options?.existingTags,
    existingSupplement: options?.existingSupplement,
  });
  return data;
}

/** 删标签后同步 NL 会话到服务端，避免 DB 陈旧态。 */
export async function syncNlSession(
  taskId: string,
  tags: NlSearchTag[],
  supplementJson: Record<string, unknown>,
): Promise<void> {
  if (USE_MOCK_API) return;
  try {
    await api.post(NL_SESSION_PATH, { taskId, tags, supplementJson });
  } catch {
    // 列表仍可用客户端状态；同步失败不阻断 UI
  }
}
