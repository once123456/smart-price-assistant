import * as ImageManipulator from 'expo-image-manipulator';
import {
  IMAGE_COMPRESS_QUALITY,
  IMAGE_MAX_EDGE,
} from '../constants/config';
import type { CompressedImage } from '../types/upload';

export async function compressImage(uri: string): Promise<CompressedImage> {
  const probe = await ImageManipulator.manipulateAsync(uri, [], {
    compress: 1,
    format: ImageManipulator.SaveFormat.JPEG,
  });

  const { width = 0, height = 0 } = probe;
  const longest = Math.max(width, height);
  const actions: ImageManipulator.Action[] = [];

  if (longest > IMAGE_MAX_EDGE) {
    if (width >= height) {
      actions.push({ resize: { width: IMAGE_MAX_EDGE } });
    } else {
      actions.push({ resize: { height: IMAGE_MAX_EDGE } });
    }
  }

  const result = await ImageManipulator.manipulateAsync(uri, actions, {
    compress: IMAGE_COMPRESS_QUALITY,
    format: ImageManipulator.SaveFormat.JPEG,
  });

  return {
    uri: result.uri,
    width: result.width ?? 0,
    height: result.height ?? 0,
  };
}
