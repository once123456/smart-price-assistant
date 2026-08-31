/** 运行模式：mock 离线演示；dev 对接本地/联调后端与真实 AI */
export type AppMode = 'mock' | 'dev';

function resolveAppMode(): AppMode {
  const mode = process.env.EXPO_PUBLIC_APP_MODE?.trim().toLowerCase();
  if (mode === 'dev') return 'dev';
  if (mode === 'mock') return 'mock';
  // 兼容旧变量 EXPO_PUBLIC_USE_MOCK=false
  if (process.env.EXPO_PUBLIC_USE_MOCK === 'false') return 'dev';
  return 'mock';
}

export const APP_MODE = resolveAppMode();
export const IS_DEV_MODE = APP_MODE === 'dev';
/** @deprecated 请使用 APP_MODE；保留供各 service 分支 */
export const USE_MOCK_API = APP_MODE === 'mock';

export const APP_MODE_LABEL: Record<AppMode, string> = {
  mock: 'Mock',
  dev: 'Dev',
};

export const APP_MODE_DESCRIPTION: Record<AppMode, string> = {
  mock: '本地 Mock 数据，无需后端',
  dev: '真实 API、AI 与业务数据（开发联调）',
};

const DEV_API_BASE = 'http://127.0.0.1:8000';

function env(key: string): string | undefined {
  const v = process.env[key];
  return v === '' ? undefined : v;
}

function path(
  envKey: string,
  devDefault: string,
  mockFallback: string,
): string {
  return env(envKey) ?? (IS_DEV_MODE ? devDefault : mockFallback);
}

export const API_BASE_URL =
  env('EXPO_PUBLIC_API_BASE_URL') ??
  (IS_DEV_MODE ? DEV_API_BASE : 'https://httpbin.org');

export const UPLOAD_PATH = path(
  'EXPO_PUBLIC_UPLOAD_PATH',
  '/api/v1/upload',
  '/post',
);

export const RECOGNIZE_PATH = path(
  'EXPO_PUBLIC_RECOGNIZE_PATH',
  '/api/v1/recognize',
  '/api/v1/recognize',
);

export const UPDATE_ATTRIBUTES_PATH = path(
  'EXPO_PUBLIC_UPDATE_ATTRIBUTES_PATH',
  '/api/v1/attributes',
  '/api/v1/attributes',
);

export const SMART_CARDS_PATH = path(
  'EXPO_PUBLIC_SMART_CARDS_PATH',
  '/api/v1/smart-cards',
  '/api/v1/smart-cards',
);

export const PRODUCTS_PATH = path(
  'EXPO_PUBLIC_PRODUCTS_PATH',
  '/api/v1/products',
  '/api/v1/products',
);

export const PLATFORM_SUMMARY_PATH = path(
  'EXPO_PUBLIC_PLATFORM_SUMMARY_PATH',
  '/api/v1/platform-summary',
  '/api/v1/platform-summary',
);

export const PLATFORM_PROMOTION_PREFERENCE_PATH = path(
  'EXPO_PUBLIC_PLATFORM_PROMOTION_PREFERENCE_PATH',
  '/api/v1/platform-promotions/preference',
  '/api/v1/platform-promotions/preference',
);

export const NL_FILTER_PATH = path(
  'EXPO_PUBLIC_NL_FILTER_PATH',
  '/api/v1/nl-filter',
  '/api/v1/nl-filter',
);

export const NL_SESSION_PATH = path(
  'EXPO_PUBLIC_NL_SESSION_PATH',
  '/api/v1/nl-session',
  '/api/v1/nl-session',
);

export const PRICE_TREND_PATH = path(
  'EXPO_PUBLIC_PRICE_TREND_PATH',
  '/api/v1/price-trend',
  '/api/v1/price-trend',
);

export const PURCHASE_PLAN_PATH = path(
  'EXPO_PUBLIC_PURCHASE_PLAN_PATH',
  '/api/v1/purchase-plan',
  '/api/v1/purchase-plan',
);

export const FOLLOW_PATH = path(
  'EXPO_PUBLIC_FOLLOW_PATH',
  '/api/v1/follow',
  '/api/v1/follow',
);

export const FOLLOW_LIST_PATH = path(
  'EXPO_PUBLIC_FOLLOW_LIST_PATH',
  '/api/v1/follow/list',
  '/api/v1/follow/list',
);

export const FOLLOW_STATUS_PATH = path(
  'EXPO_PUBLIC_FOLLOW_STATUS_PATH',
  '/api/v1/follow/status',
  '/api/v1/follow/status',
);

export const FOLLOW_REMOVE_PATH = path(
  'EXPO_PUBLIC_FOLLOW_REMOVE_PATH',
  '/api/v1/follow/remove',
  '/api/v1/follow/remove',
);

export const FOLLOW_CHECK_PATH = path(
  'EXPO_PUBLIC_FOLLOW_CHECK_PATH',
  '/api/v1/follow/check',
  '/api/v1/follow/check',
);

export const PERSONALIZED_RANK_PATH = path(
  'EXPO_PUBLIC_PERSONALIZED_RANK_PATH',
  '/api/v1/personalized-rank',
  '/api/v1/personalized-rank',
);

export const MOBILE_RECOGNITION_FLOW_PATH = path(
  'EXPO_PUBLIC_MOBILE_RECOGNITION_FLOW_PATH',
  '/api/v1/mobile/recognition-flow',
  '/api/v1/mobile/recognition-flow',
);

export const MOBILE_RESULT_PATH = path(
  'EXPO_PUBLIC_MOBILE_RESULT_PATH',
  '/api/v1/mobile/result',
  '/api/v1/mobile/result',
);

export const MOBILE_RESULT_ATTRIBUTES_PATH = path(
  'EXPO_PUBLIC_MOBILE_RESULT_ATTRIBUTES_PATH',
  '/api/v1/mobile/result/{taskId}/attributes',
  '/api/v1/mobile/result/{taskId}/attributes',
);

export const UPLOAD_FIELD_NAME = 'image';

export const IMAGE_MAX_EDGE = 1280;
export const IMAGE_COMPRESS_QUALITY = 0.7;

export const APP_VERSION = '1.0.0';
