import { RECOGNIZE_PATH, UPDATE_ATTRIBUTES_PATH, USE_MOCK_API } from '../constants/config';
import {
  mockRecognize,
  mockRecognizeWithPolling,
  mockUpdateAttributes,
  type RecognizePhase,
} from '../mocks/recognize';
import type { AttributeUpdatePayload, RecognizeResult } from '../types/recognize';
import { api } from './api';

export async function recognize(
  taskId: string,
  imageUrl: string,
  onPhase?: (phase: RecognizePhase) => void,
): Promise<RecognizeResult> {
  if (USE_MOCK_API) {
    return mockRecognizeWithPolling(taskId, imageUrl, onPhase);
  }
  const { data } = await api.post<RecognizeResult>(RECOGNIZE_PATH, { taskId });
  return { ...data, imageUrl: imageUrl || data.imageUrl };
}

export async function updateAttributes(
  taskId: string,
  imageUrl: string,
  payload: AttributeUpdatePayload,
): Promise<RecognizeResult> {
  if (USE_MOCK_API) {
    return mockUpdateAttributes(taskId, imageUrl, payload);
  }
  const { data } = await api.patch<RecognizeResult>(UPDATE_ATTRIBUTES_PATH, {
    taskId,
    ...payload,
  });
  return { ...data, imageUrl: imageUrl || data.imageUrl };
}
