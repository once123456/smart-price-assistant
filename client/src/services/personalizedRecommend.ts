import { PERSONALIZED_RANK_PATH, USE_MOCK_API } from '../constants/config';
import { getHistoryRecords } from './history';
import { mockFetchPersonalizedRank } from '../mocks/personalizedRecommend';
import type {
  PersonalizedRankItem,
  PersonalizedRankResponse,
} from '../types/recommendation';
import type { ProductItem } from '../types/product';
import { api } from './api';

type ApiPersonalizedPayload = {
  items?: unknown[];
  reason?: string;
  title?: string;
  subtitle?: string;
  basedOnHistory?: boolean;
  _meta?: { basedOnHistory?: boolean; historyCount?: number };
};

function isRankRow(row: unknown): row is PersonalizedRankItem {
  return (
    typeof row === 'object' &&
    row !== null &&
    'item' in row &&
    typeof (row as PersonalizedRankItem).item?.id === 'string'
  );
}

function isProductItem(row: unknown): row is ProductItem {
  return (
    typeof row === 'object' &&
    row !== null &&
    'id' in row &&
    typeof (row as ProductItem).id === 'string'
  );
}

/** 将服务端 BFF 形状适配为 PersonalizedRankResponse（items 可能是裸 ProductItem[]） */
function normalizePersonalizedRankResponse(
  data: ApiPersonalizedPayload,
  historyCount: number,
): PersonalizedRankResponse {
  const meta = data._meta;
  const basedOnHistory = Boolean(
    data.basedOnHistory ?? meta?.basedOnHistory ?? historyCount > 0,
  );
  const defaultReason = (data.reason as string) || '根据你的识物历史偏好推荐';

  const items: PersonalizedRankItem[] = (data.items ?? [])
    .map((row, index) => {
      if (isRankRow(row)) {
        return row;
      }
      if (isProductItem(row)) {
        return {
          rank: index + 1,
          item: row,
          reason: defaultReason,
        };
      }
      return null;
    })
    .filter((row): row is PersonalizedRankItem => row !== null);

  let subtitle = data.subtitle;
  if (!subtitle && basedOnHistory && historyCount > 0) {
    subtitle = '根据你的识物历史';
  }
  if (!subtitle) {
    subtitle = '为你精选全网高性价比好物';
  }

  return {
    title: data.title || '推荐榜单',
    subtitle,
    items,
    basedOnHistory,
  };
}

export async function fetchPersonalizedRank(): Promise<PersonalizedRankResponse> {
  const history = await getHistoryRecords();
  if (USE_MOCK_API) {
    return mockFetchPersonalizedRank(history);
  }
  const { data } = await api.post<ApiPersonalizedPayload>(
    PERSONALIZED_RANK_PATH,
    {
      historyCount: history.length,
      history: history.map((r) => ({ attributes: r.attributes })),
      lastAttributes: history[0]?.attributes,
    },
  );
  return normalizePersonalizedRankResponse(data, history.length);
}
