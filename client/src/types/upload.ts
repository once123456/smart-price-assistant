export interface CompressedImage {
  uri: string;
  width: number;
  height: number;
}

export interface UploadResponse {
  success: boolean;
  taskId?: string;
  message?: string;
  raw?: unknown;
}
