import axios, { AxiosError, isAxiosError } from 'axios';
import { API_BASE_URL, IS_DEV_MODE } from '../constants/config';

export class ApiError extends Error {
  constructor(
    message: string,
    public readonly code?: string,
    public readonly status?: number,
  ) {
    super(message);
    this.name = 'ApiError';
  }
}

export const api = axios.create({
  baseURL: API_BASE_URL,
  timeout: IS_DEV_MODE ? 60000 : 30000,
  headers: {
    Accept: 'application/json',
  },
});

api.interceptors.response.use(
  (response) => response,
  (error: AxiosError) => {
    if (!error.response) {
      if (error.code === 'ECONNABORTED') {
        return Promise.reject(new ApiError('请求超时，请检查网络后重试', 'TIMEOUT'));
      }
      const hint = IS_DEV_MODE
        ? `无法连接后端 ${API_BASE_URL}。真机请用电脑 WLAN IP（非 127.0.0.1），并确认 Django 已 runserver 0.0.0.0:8000`
        : '网络连接失败，请检查网络设置';
      return Promise.reject(new ApiError(hint, 'NETWORK_ERROR'));
    }
    const status = error.response.status;
    const body = error.response.data as { error?: string; message?: string } | undefined;
    const serverMsg =
      (typeof body?.error === 'string' && body.error.trim()) ||
      (typeof body?.message === 'string' && body.message.trim()) ||
      '';
    const message =
      status >= 500
        ? '服务器繁忙，请稍后重试'
        : status === 413
          ? '图片过大，请重新拍摄'
          : serverMsg || (status >= 400 ? `请求失败（${status}）` : `上传失败（${status}）`);
    return Promise.reject(new ApiError(message, 'HTTP_ERROR', status));
  },
);

export function getErrorMessage(error: unknown): string {
  if (error instanceof ApiError) {
    return error.message;
  }
  if (isAxiosError(error)) {
    return error.message;
  }
  if (error instanceof Error) {
    return error.message;
  }
  return '未知错误，请重试';
}
