import { UPLOAD_FIELD_NAME, UPLOAD_PATH, USE_MOCK_API } from '../constants/config';
import { generateTaskId } from '../mocks/recognize';
import type { CompressedImage, UploadResponse } from '../types/upload';
import { api } from './api';

export async function uploadImage(image: CompressedImage): Promise<UploadResponse> {
  if (USE_MOCK_API) {
    await new Promise((r) => setTimeout(r, 600));
    const taskId = generateTaskId();
    return {
      success: true,
      taskId,
      message: '上传成功',
      raw: { taskId },
    };
  }

  const formData = new FormData();
  formData.append(UPLOAD_FIELD_NAME, {
    uri: image.uri,
    name: 'product.jpg',
    type: 'image/jpeg',
  } as unknown as Blob);

  const response = await api.post(UPLOAD_PATH, formData, {
    headers: {
      'Content-Type': 'multipart/form-data',
    },
  });

  const data = response.data as Record<string, unknown> | undefined;

  return {
    success: true,
    taskId:
      typeof data?.taskId === 'string' ? data.taskId : generateTaskId(),
    message: '上传成功',
    raw: response.data,
  };
}
