import { createBottomTabNavigator } from '@react-navigation/bottom-tabs';
import { useNavigation } from '@react-navigation/native';
import type { NavigationProp } from '@react-navigation/native';
import { Ionicons } from '@expo/vector-icons';
import { StyleSheet, View } from 'react-native';
import { CameraTabButton } from '../components/CameraTabButton';
import { PriceAlertScreen } from '../screens/PriceAlertScreen';
import { HomeScreen } from '../screens/HomeScreen';
import { ProfileScreen } from '../screens/ProfileScreen';
import { useTheme, type AppTheme } from '../contexts/ThemeContext';
import { spacing, typography } from '../constants/theme';
import { useThemedStyles } from '../hooks/useThemedStyles';
import { usePriceAlertMonitor } from '../hooks/usePriceAlertMonitor';
import type { MainTabParamList, RootStackParamList } from './types';

const Tab = createBottomTabNavigator<MainTabParamList>();

function CameraTabPlaceholder() {
  const styles = useThemedStyles(createStyles);
  return <View style={styles.placeholder} />;
}

export function MainTabNavigator() {
  const { colors } = useTheme();
  const styles = useThemedStyles(createStyles);
  const stackNav = useNavigation<NavigationProp<RootStackParamList>>();
  usePriceAlertMonitor();

  return (
    <Tab.Navigator
      initialRouteName="Home"
      screenOptions={{
        headerShown: false,
        tabBarActiveTintColor: colors.primary,
        tabBarInactiveTintColor: colors.textMuted,
        tabBarLabelStyle: styles.tabLabel,
        tabBarStyle: styles.tabBar,
        sceneStyle: styles.scene,
      }}
    >
      <Tab.Screen
        name="Home"
        component={HomeScreen}
        options={{
          title: '首页',
          tabBarIcon: ({ color, size }) => (
            <Ionicons name="grid-outline" size={size} color={color} />
          ),
        }}
      />
      <Tab.Screen
        name="PriceAlertTab"
        component={PriceAlertScreen}
        options={{
          title: '提醒',
          tabBarIcon: ({ color, size }) => (
            <Ionicons name="notifications-outline" size={size} color={color} />
          ),
        }}
      />
      <Tab.Screen
        name="CameraTab"
        component={CameraTabPlaceholder}
        options={{
          title: '拍照',
          tabBarLabel: () => null,
          tabBarButton: (props) => (
            <CameraTabButton
              {...props}
              onPressCamera={() => stackNav.navigate('Camera')}
            />
          ),
        }}
        listeners={({ navigation }) => ({
          tabPress: (e) => {
            e.preventDefault();
            const parent = navigation.getParent() as NavigationProp<RootStackParamList> | undefined;
            parent?.navigate('Camera');
          },
        })}
      />
      <Tab.Screen
        name="Profile"
        component={ProfileScreen}
        options={{
          title: '我的',
          tabBarIcon: ({ color, size }) => (
            <Ionicons name="person-outline" size={size} color={color} />
          ),
        }}
      />
    </Tab.Navigator>
  );
}

function createStyles(theme: AppTheme) {
  const { colors } = theme;
  return StyleSheet.create({
    scene: {
      flex: 1,
      backgroundColor: colors.background,
    },
    tabBar: {
      height: 62,
      paddingTop: spacing.xs,
      paddingBottom: spacing.sm,
      backgroundColor: colors.surface,
      borderTopColor: colors.border,
      borderTopWidth: StyleSheet.hairlineWidth,
    },
    tabLabel: {
      fontSize: typography.small,
      fontWeight: '600',
    },
    placeholder: {
      flex: 1,
      backgroundColor: colors.background,
    },
  });
}
