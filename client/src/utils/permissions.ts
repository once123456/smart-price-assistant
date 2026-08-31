import { Camera } from 'expo-camera';
import * as ImagePicker from 'expo-image-picker';
import { Linking, Alert } from 'react-native';

export type PermissionStatus = 'granted' | 'denied' | 'undetermined';

export async function requestCameraPermission(): Promise<PermissionStatus> {
  const { status, canAskAgain } = await Camera.requestCameraPermissionsAsync();
  if (status === 'granted') return 'granted';
  if (!canAskAgain) return 'denied';
  return status === 'undetermined' ? 'undetermined' : 'denied';
}

export async function getCameraPermission(): Promise<PermissionStatus> {
  const { status } = await Camera.getCameraPermissionsAsync();
  if (status === 'granted') return 'granted';
  if (status === 'denied') return 'denied';
  return 'undetermined';
}

export async function requestMediaLibraryPermission(): Promise<PermissionStatus> {
  const { status, canAskAgain } =
    await ImagePicker.requestMediaLibraryPermissionsAsync();
  if (status === 'granted') return 'granted';
  if (!canAskAgain) return 'denied';
  return status === 'undetermined' ? 'undetermined' : 'denied';
}

export function showPermissionDeniedAlert(type: 'camera' | 'gallery'): void {
  const label = type === 'camera' ? '相机' : '相册';
  Alert.alert(
    `需要${label}权限`,
    `请在系统设置中允许本应用访问${label}，以便拍摄或选择商品图片。`,
    [
      { text: '取消', style: 'cancel' },
      { text: '去设置', onPress: () => Linking.openSettings() },
    ],
  );
}
