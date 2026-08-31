import { useNavigation } from '@react-navigation/native';
import type { NavigationProp } from '@react-navigation/native';
import type { RootStackParamList } from './types';

/** 从 Tab 子页面获取根 Stack 导航，用于跳转 Camera / RecognitionResult 等 */
export function useAppNavigation(): NavigationProp<RootStackParamList> {
  const navigation = useNavigation<NavigationProp<RootStackParamList>>();
  const parent = navigation.getParent();
  if (parent) {
    return parent as NavigationProp<RootStackParamList>;
  }
  return navigation;
}
