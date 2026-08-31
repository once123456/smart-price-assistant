import type { NlFilterResponse, NlSearchTag } from '../types/filter';
import type { ParseNaturalLanguageOptions } from '../services/llmFilter';
import { mergeTagsRound } from '../utils/nlTags';
import { mockDelay } from './delay';

function makeTag(
  label: string,
  type: NlSearchTag['type'],
  payload: Record<string, unknown>,
): NlSearchTag {
  return {
    id: `mock_${Date.now()}_${Math.random().toString(36).slice(2, 6)}`,
    label,
    type,
    payload,
  };
}

export async function mockParseNaturalLanguage(
  query: string,
  _taskId?: string,
  options?: ParseNaturalLanguageOptions,
): Promise<NlFilterResponse> {
  await mockDelay(700);
  const q = query.toLowerCase();
  const roundTags: NlSearchTag[] = [];
  let triggerRecall = false;
  const supplementJson: Record<string, unknown> = {};
  let sortBy = '';

  const priceMatch = query.match(/(\d+)\s*元/);
  let maxPrice: number | undefined;
  if (priceMatch) {
    maxPrice = Number(priceMatch[1]);
  }
  if (q.includes('以内') && !maxPrice) {
    const m = query.match(/(\d+)/);
    if (m) maxPrice = Number(m[1]);
  }
  if (maxPrice) {
    roundTags.push(makeTag(`${maxPrice}元以下`, 'hard_filter', { maxPrice }));
  }

  if (query.includes('白色')) {
    roundTags.push(makeTag('白色', 'hard_filter', { color: '白色' }));
  }
  if (query.includes('黑色')) {
    roundTags.push(makeTag('黑色', 'hard_filter', { color: '黑色' }));
  }
  const storageM = query.match(/(\d+)\s*[Gg]/);
  if (storageM) {
    roundTags.push(makeTag(`${storageM[1]}G`, 'hard_filter', { storage: `${storageM[1]}G` }));
  }
  if (query.includes('女生') || query.includes('女')) {
    roundTags.push(makeTag('女款', 'hard_filter', { keyword: '女' }));
  }
  if (query.includes('男生') || query.includes('男')) {
    roundTags.push(makeTag('男款', 'hard_filter', { keyword: '男' }));
  }

  const ratingMatch = query.match(/([\d.]+)\s*分/);
  if (ratingMatch) {
    roundTags.push(makeTag(`${ratingMatch[1]}分以上`, 'hard_filter', { minRating: Number(ratingMatch[1]) }));
  }

  if (q.includes('杂牌') || q.includes('不要杂牌')) {
    roundTags.push(makeTag('排除杂牌', 'hard_filter', { excludeBrands: ['杂牌', '无品牌'] }));
  }
  if (q.includes('平价') || q.includes('学生')) {
    roundTags.push(makeTag('200元以下', 'hard_filter', { maxPrice: 200 }));
  }

  if (q.includes('送礼')) {
    triggerRecall = true;
    roundTags.push(makeTag('适合送礼', 'soft_preference', { preferences: { gift: 0.8 } }));
  }
  if (q.includes('性价比')) {
    triggerRecall = true;
    roundTags.push(makeTag('性价比高', 'soft_preference', { preferences: { value_for_money: 0.7 } }));
  }
  if (q.includes('轻薄')) {
    triggerRecall = true;
    roundTags.push(makeTag('轻薄', 'soft_preference', { preferences: { lightweight: 0.7 } }));
  }

  if (q.includes('便宜') || q.includes('低价')) {
    sortBy = 'price_asc';
    roundTags.push(makeTag('价格从低到高', 'sort_only', { sortBy: 'price_asc' }));
  }

  const existing = options?.existingTags ?? [];
  const tags = mergeTagsRound(existing, roundTags);
  const filters = tags
    .filter((t) => t.type === 'hard_filter')
    .reduce<NlFilterResponse['filters']>((acc, t) => ({ ...acc, ...t.payload }), {});

  if (tags.some((t) => t.type === 'soft_preference')) {
    const prefs: Record<string, number> = {};
    for (const t of tags) {
      if (t.type === 'soft_preference' && t.payload?.preferences) {
        Object.assign(prefs, t.payload.preferences as Record<string, number>);
      }
    }
    supplementJson.preferences = prefs;
    triggerRecall = true;
  }

  const parts = roundTags.map((t) => t.label);

  return {
    filters,
    sortBy,
    interpretation: parts.length > 0 ? parts.join(' · ') : query,
    intent: roundTags.length > 1 ? 'mixed' : roundTags[0]?.type ?? 'hard_filter',
    tag: roundTags[roundTags.length - 1],
    tags,
    supplementJson,
    triggerRecall,
  };
}
