import type { NlSearchTag } from '../types/filter';
import type { ProductFilters } from '../types/product';

export function rebuildStateFromTags(tags: NlSearchTag[]): {
  filters: ProductFilters;
  supplementJson: Record<string, unknown>;
  triggerRecall: boolean;
} {
  const filters: ProductFilters = {};
  const supplementJson: Record<string, unknown> = {};
  const preferences: Record<string, number> = {};
  const recallExpansion: Record<string, unknown> = {};
  let triggerRecall = false;

  for (const tag of tags) {
    const payload = tag.payload ?? {};
    if (tag.type === 'hard_filter') {
      Object.assign(filters, payload);
    } else if (tag.type === 'attribute_recall') {
      triggerRecall = true;
      for (const [k, v] of Object.entries(payload)) {
        if (k === 'recallExpansion' && v && typeof v === 'object') {
          Object.assign(recallExpansion, v);
        } else if (k === 'preferences' && v && typeof v === 'object') {
          Object.assign(preferences, v);
        } else if (k === 'keywords' && Array.isArray(v)) {
          const existing = (supplementJson.keywords as string[]) ?? [];
          supplementJson.keywords = [...new Set([...existing, ...v])];
        } else if (v != null && v !== '') {
          supplementJson[k] = v;
        }
      }
    } else if (tag.type === 'soft_preference') {
      triggerRecall = true;
      const prefs = payload.preferences as Record<string, number> | undefined;
      if (prefs) Object.assign(preferences, prefs);
      const exp = payload.recallExpansion as Record<string, unknown> | undefined;
      if (exp) {
        for (const [ek, ev] of Object.entries(exp)) {
          if (Array.isArray(ev)) {
            const cur = (recallExpansion[ek] as string[]) ?? [];
            recallExpansion[ek] = [...new Set([...cur, ...ev])];
          } else {
            recallExpansion[ek] = ev;
          }
        }
      }
    }
  }

  if (Object.keys(preferences).length > 0) {
    supplementJson.preferences = preferences;
  }
  if (Object.keys(recallExpansion).length > 0) {
    supplementJson.recallExpansion = recallExpansion;
  }

  return { filters, supplementJson, triggerRecall };
}

export function removeTag(tags: NlSearchTag[], tagId: string): NlSearchTag[] {
  return tags.filter((t) => t.id !== tagId);
}

const HARD_FILTER_EXCLUSIVE_KEYS = new Set([
  'maxPrice', 'minPrice', 'color', 'brand', 'storage', 'minRating',
  'keyword', 'shop', 'excludeBrands', 'platformInclude',
]);

function hardFilterConflicts(a: NlSearchTag, b: NlSearchTag): boolean {
  if (a.type !== 'hard_filter' || b.type !== 'hard_filter') return false;
  const aKeys = Object.keys(a.payload ?? {});
  const bKeys = Object.keys(b.payload ?? {});
  return aKeys.some((k) => bKeys.includes(k) && HARD_FILTER_EXCLUSIVE_KEYS.has(k));
}

/** 合并标签列表（同 hard_filter key 替换旧标签）。 */
export function mergeTagsRound(existing: NlSearchTag[], incoming: NlSearchTag[]): NlSearchTag[] {
  let out = [...existing];
  for (const tag of incoming) {
    if (tag.type === 'hard_filter') {
      out = out.filter((t) => !hardFilterConflicts(t, tag));
    }
    out = out.filter((t) => t.id !== tag.id);
    out.push(tag);
  }
  return out;
}

/** 合并服务端 tags 与本地 tags（以本地为 base，incoming 增量合并）。 */
export function mergeTagsFromResponse(
  localTags: NlSearchTag[],
  responseTags: NlSearchTag[] | undefined,
  responseTag: NlSearchTag | undefined,
): NlSearchTag[] {
  if (responseTags && responseTags.length > 0) {
    return mergeTagsRound(localTags, responseTags);
  }
  if (responseTag && !localTags.some((t) => t.id === responseTag.id)) {
    return mergeTagsRound(localTags, [responseTag]);
  }
  return localTags;
}
