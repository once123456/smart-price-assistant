import { Image } from 'react-native';
import * as ImageManipulator from 'expo-image-manipulator';

export interface CropRect {
  originX: number;
  originY: number;
  width: number;
  height: number;
}

export interface DisplayCropRect {
  left: number;
  top: number;
  width: number;
  height: number;
}

export interface ImageBounds {
  left: number;
  top: number;
  width: number;
  height: number;
}

export interface RegionChangeMeta {
  containerSize: { width: number; height: number };
  imageBounds: ImageBounds;
}

export interface NormalizedImage {
  uri: string;
  width: number;
  height: number;
}

export async function getImageSize(
  uri: string,
): Promise<{ width: number; height: number }> {
  return new Promise((resolve, reject) => {
    Image.getSize(
      uri,
      (width, height) => resolve({ width, height }),
      reject,
    );
  });
}

/** 烘焙 EXIF 方向，避免 getSize 与裁剪像素不一致 */
export async function normalizeImageOrientation(
  uri: string,
): Promise<NormalizedImage> {
  const result = await ImageManipulator.manipulateAsync(uri, [], {
    compress: 1,
    format: ImageManipulator.SaveFormat.JPEG,
  });
  return {
    uri: result.uri,
    width: result.width ?? 0,
    height: result.height ?? 0,
  };
}

/** resizeMode=contain 时图片在容器内的实际显示区域 */
export function getContainedImageBounds(
  containerW: number,
  containerH: number,
  imageW: number,
  imageH: number,
): ImageBounds {
  if (containerW <= 0 || containerH <= 0 || imageW <= 0 || imageH <= 0) {
    return { left: 0, top: 0, width: 0, height: 0 };
  }
  const scale = Math.min(containerW / imageW, containerH / imageH);
  const renderedW = imageW * scale;
  const renderedH = imageH * scale;
  return {
    left: (containerW - renderedW) / 2,
    top: (containerH - renderedH) / 2,
    width: renderedW,
    height: renderedH,
  };
}

/** 选框覆盖整张可见图片（contain 后的实际区域） */
export function fullImageRect(bounds: ImageBounds): DisplayCropRect {
  return clampDisplayRectToBounds(
    {
      left: bounds.left,
      top: bounds.top,
      width: bounds.width,
      height: bounds.height,
    },
    bounds,
  );
}

export function clampDisplayRectToBounds(
  rect: DisplayCropRect,
  bounds: ImageBounds,
  minSize = 72,
): DisplayCropRect {
  if (bounds.width <= 0 || bounds.height <= 0) {
    return rect;
  }
  let width = Math.max(minSize, Math.min(rect.width, bounds.width));
  let height = Math.max(minSize, Math.min(rect.height, bounds.height));
  let left = rect.left;
  let top = rect.top;

  left = Math.max(bounds.left, Math.min(left, bounds.left + bounds.width - width));
  top = Math.max(bounds.top, Math.min(top, bounds.top + bounds.height - height));

  if (left + width > bounds.left + bounds.width) {
    width = bounds.left + bounds.width - left;
  }
  if (top + height > bounds.top + bounds.height) {
    height = bounds.top + bounds.height - top;
  }

  width = Math.max(minSize, width);
  height = Math.max(minSize, height);

  return { left, top, width, height };
}

/** 将显示区域内的选框坐标转换为原图像素裁剪区域 */
export function displayRectToImageCrop(
  displayRect: DisplayCropRect,
  displaySize: { width: number; height: number },
  imageSize: { width: number; height: number },
  imageBounds?: ImageBounds,
): CropRect {
  const bounds =
    imageBounds ??
    getContainedImageBounds(
      displaySize.width,
      displaySize.height,
      imageSize.width,
      imageSize.height,
    );
  const clamped = clampDisplayRectToBounds(displayRect, bounds);

  if (bounds.width <= 0 || bounds.height <= 0) {
    return {
      originX: 0,
      originY: 0,
      width: imageSize.width,
      height: imageSize.height,
    };
  }

  const relLeft = (clamped.left - bounds.left) / bounds.width;
  const relTop = (clamped.top - bounds.top) / bounds.height;
  const relW = clamped.width / bounds.width;
  const relH = clamped.height / bounds.height;

  let originX = Math.round(relLeft * imageSize.width);
  let originY = Math.round(relTop * imageSize.height);
  let width = Math.round(relW * imageSize.width);
  let height = Math.round(relH * imageSize.height);

  originX = Math.max(0, Math.min(originX, imageSize.width - 1));
  originY = Math.max(0, Math.min(originY, imageSize.height - 1));
  width = Math.max(1, Math.min(width, imageSize.width - originX));
  height = Math.max(1, Math.min(height, imageSize.height - originY));

  return { originX, originY, width, height };
}

export async function cropImageUri(
  uri: string,
  crop: CropRect,
): Promise<string> {
  const result = await ImageManipulator.manipulateAsync(
    uri,
    [{ crop }],
    { compress: 0.92, format: ImageManipulator.SaveFormat.JPEG },
  );
  return result.uri;
}
