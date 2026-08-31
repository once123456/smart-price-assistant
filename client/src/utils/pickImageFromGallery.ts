import * as ImagePicker from 'expo-image-picker';
import { Alert } from 'react-native';
import {
  requestMediaLibraryPermission,
  showPermissionDeniedAlert,
} from './permissions';

export async function pickImageFromGallery(): Promise<string | null> {
  const permission = await requestMediaLibraryPermission();
  if (permission !== 'granted') {
    showPermissionDeniedAlert('gallery');
    return null;
  }

  try {
    const result = await ImagePicker.launchImageLibraryAsync({
      mediaTypes: ['images'],
      allowsMultipleSelection: false,
      quality: 1,
    });

    if (result.canceled || !result.assets[0]?.uri) {
      return null;
    }
    return result.assets[0].uri;
  } catch {
    Alert.alert('选择失败', '无法打开相册，请稍后重试');
    return null;
  }
}
