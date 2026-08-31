import {
  IS_DEV_MODE,
  MOBILE_RECOGNITION_FLOW_PATH,
  MOBILE_RESULT_ATTRIBUTES_PATH,
  MOBILE_RESULT_PATH,
  USE_MOCK_API,
} from '../constants/config';
import {
  mockRecognizeWithPolling,
  type RecognizePhase,
} from '../mocks/recognize';
import { mockFetchSmartCards } from '../mocks/smartCards';
import type { AttributeUpdatePayload } from '../types/recognize';
import type { MobileResultBundle } from '../types/mobileResult';
import { api } from './api';

function mobileAttributesPath(taskId: string): string {
  const base = MOBILE_RESULT_ATTRIBUTES_PATH.replace('{taskId}', taskId);
  return base.includes('{taskId}')
    ? `/api/v1/mobile/result/${taskId}/attributes`
    : base;
}

async function mockMobileBundle(
  taskId: string,
  imageUrl: string,
  onPhase?: (phase: RecognizePhase) => void,
): Promise<MobileResultBundle> {
  const recognition = await mockRecognizeWithPolling(taskId, imageUrl, onPhase);
  const cards = await mockFetchSmartCards(taskId, recognition);
  return {
    taskId,
    status: 'ready',
    version: 1,
    recognition,
    cards,
    _meta: {
      visionProvider: 'mock',
      alignmentProvider: 'off',
      nlProvider: 'mock',
    },
  };
}

export async function runRecognitionFlow(
  taskId: string,
  imageUrl?: string,
  onPhase?: (phase: RecognizePhase) => void,
): Promise<MobileResultBundle> {
  if (USE_MOCK_API) {
    return mockMobileBundle(taskId, imageUrl ?? '', onPhase);
  }
  if (onPhase) {
    onPhase('parsing');
    onPhase('generating');
  }
  const { data } = await api.post<MobileResultBundle>(MOBILE_RECOGNITION_FLOW_PATH, {
    taskId,
    imageUrl: imageUrl ?? '',
  });
  if (data.recognition && imageUrl) {
    data.recognition.imageUrl = imageUrl;
  }
  return data;
}

export async function fetchMobileResult(taskId: string): Promise<MobileResultBundle> {
  if (USE_MOCK_API) {
    return mockMobileBundle(taskId, '');
  }
  const { data } = await api.get<MobileResultBundle>(MOBILE_RESULT_PATH, {
    params: { taskId },
  });
  return data;
}

export async function patchMobileAttributes(
  taskId: string,
  payload: AttributeUpdatePayload,
  version?: number,
): Promise<MobileResultBundle> {
  if (USE_MOCK_API) {
    const { mockUpdateAttributes } = await import('../mocks/recognize');
    const recognition = await mockUpdateAttributes(taskId, '', payload);
    const cards = await mockFetchSmartCards(taskId, recognition);
    return {
      taskId,
      status: 'ready',
      version: (version ?? 1) + 1,
      recognition,
      cards,
    };
  }
  const { data } = await api.patch<MobileResultBundle>(
    mobileAttributesPath(taskId),
    { ...payload, version },
  );
  return data;
}

/** Dev 模式是否优先走 BFF 聚合接口 */
export const USE_MOBILE_BFF = IS_DEV_MODE;
