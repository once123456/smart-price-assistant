import { useNavigation, useNavigationState } from '@react-navigation/native';
import type { NavigationProp } from '@react-navigation/native';
import type { RootStackParamList } from './types';

const CAPTURE_FLOW_SCREENS = new Set<keyof RootStackParamList>([
  'Camera',
  'Preview',
  'RecognitionResult',
  'PlatformSelect',
  'ProductList',
  'ProductDetail',
]);

export function navigateToHomeFromCaptureFlow(
  navigation: NavigationProp<RootStackParamList>,
): void {
  navigation.reset({
    index: 0,
    routes: [{ name: 'MainTabs', params: { screen: 'Home' } }],
  });
}

export function useIsCaptureFlow(): boolean {
  return useNavigationState((state) => {
    const hasCamera = state.routes.some((r) => r.name === 'Camera');
    const current = state.routes[state.index ?? 0]?.name as keyof RootStackParamList;
    return hasCamera && CAPTURE_FLOW_SCREENS.has(current);
  });
}

export function useNavigateToHomeFromCaptureFlow(): () => void {
  const navigation = useNavigation<NavigationProp<RootStackParamList>>();
  return () => navigateToHomeFromCaptureFlow(navigation);
}
