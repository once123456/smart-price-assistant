const JSON_PUNCT = new Set(['[', ']', '"', "'", '{', '}', ',']);

function isJsonFragment(text: string): boolean {
  const s = text.trim();
  return !s || (s.length === 1 && JSON_PUNCT.has(s));
}

/** 去掉首尾 JSON/引号残留，折叠空白 */
export function cleanAiTextLine(text: unknown, maxLen = 200): string {
  let s = String(text ?? '').trim();
  if (!s) return '';

  while (
    s.length >= 2 &&
    ((s.startsWith('"') && s.endsWith('"')) ||
      (s.startsWith("'") && s.endsWith("'")) ||
      (s.startsWith('[') && s.endsWith(']')))
  ) {
    s = s.slice(1, -1).trim();
  }

  s = s.replace(/^[\s[\]",']+|[\s[\]",']+$/g, '').replace(/\s+/g, ' ').trim();
  if (isJsonFragment(s)) return '';
  return s.slice(0, maxLen);
}

/** 将 why/warnings 规范为字符串列表（兼容误传 JSON 字符串） */
export function coerceAiTextLines(
  value: unknown,
  maxItems = 5,
  maxLen = 200,
): string[] {
  if (value == null) return [];

  let items: unknown[];
  if (Array.isArray(value)) {
    items = value;
  } else if (typeof value === 'string') {
    const text = value.trim();
    if (!text) return [];
    if (text.startsWith('[')) {
      try {
        const parsed: unknown = JSON.parse(text);
        items = Array.isArray(parsed) ? parsed : [text];
      } catch {
        items = [text];
      }
    } else {
      items = [text];
    }
  } else {
    items = [value];
  }

  const out: string[] = [];
  for (const item of items) {
    if (typeof item === 'string' && item.trim().startsWith('[')) {
      const nested = coerceAiTextLines(item, maxItems - out.length, maxLen);
      for (const line of nested) {
        if (!out.includes(line)) out.push(line);
        if (out.length >= maxItems) return out;
      }
      continue;
    }
    const line = cleanAiTextLine(item, maxLen);
    if (line && !out.includes(line)) out.push(line);
    if (out.length >= maxItems) break;
  }
  return out;
}
