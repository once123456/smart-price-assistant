import {
  DarkTheme,
  DefaultTheme,
  NavigationContainer,
} from '@react-navigation/native';
import { createNativeStackNavigator } from '@react-navigation/native-stack';
import { useMemo } from 'react';
import { usePriceDropNotificationHandler } from '../hooks/usePriceDropNotificationHandler';
import { navigationRef } from './navigationRef';
import { CameraScreen } from '../screens/CameraScreen';
import { PreviewScreen } from '../screens/PreviewScreen';
import { PriceAlertSettingsScreen } from '../screens/PriceAlertSettingsScreen';
import { PriceTrendScreen } from '../screens/PriceTrendScreen';
import { PlatformSelectScreen } from '../screens/PlatformSelectScreen';
import { ProductDetailScreen } from '../screens/ProductDetailScreen';
import { ProductListScreen } from '../screens/ProductListScreen';
import { RecognitionResultScreen } from '../screens/RecognitionResultScreen';
import { useTheme } from '../contexts/ThemeContext';
import { MainTabNavigator } from './MainTabNavigator';
import type { RootStackParamList } from './types';

const Stack = createNativeStackNavigator<RootStackParamList>();

export function RootNavigator() {
  const { colors, isDark } = useTheme();
  usePriceDropNotificationHandler();

  const navTheme = useMemo(() => {
    const base = isDark ? DarkTheme : DefaultTheme;
    return {
      ...base,
      colors: {
        ...base.colors,
        background: colors.background,
        card: colors.surface,
        text: colors.text,
        border: colors.border,
        primary: colors.primary,
      },
    };
  }, [colors, isDark]);

  return (
    <NavigationContainer ref={navigationRef} theme={navTheme}>
      <Stack.Navigator
        screenOptions={{
          headerShown: false,
          contentStyle: { backgroundColor: colors.background },
          animation: 'slide_from_right',
        }}
      >
        <Stack.Screen name="MainTabs" component={MainTabNavigator} />
        <Stack.Screen
          name="Camera"
          component={CameraScreen}
          options={{ presentation: 'fullScreenModal', animation: 'slide_from_bottom' }}
        />
        <Stack.Screen name="Preview" component={PreviewScreen} />
        <Stack.Screen name="RecognitionResult" component={RecognitionResultScreen} />
        <Stack.Screen name="PlatformSelect" component={PlatformSelectScreen} />
        <Stack.Screen name="ProductList" component={ProductListScreen} />
        <Stack.Screen name="ProductDetail" component={ProductDetailScreen} />
        <Stack.Screen
          name="PriceAlertSettings"
          component={PriceAlertSettingsScreen}
        />
        <Stack.Screen name="PriceTrend" component={PriceTrendScreen} />
      </Stack.Navigator>
    </NavigationContainer>
  );
}
