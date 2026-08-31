import { Ionicons } from '@expo/vector-icons';
import { useFocusEffect, useNavigation } from '@react-navigation/native';
import type { BottomTabNavigationProp } from '@react-navigation/bottom-tabs';
import { useCallback, useState } from 'react';
import {
  Pressable,
  ScrollView,
  StyleSheet,
  Text,
  View,
} from 'react-native';
import { ScreenHeader } from '../components/ScreenHeader';
import { APP_VERSION } from '../constants/config';
import type { AppTheme } from '../contexts/ThemeContext';
import { useTheme } from '../contexts/ThemeContext';
import { radius, spacing, typography } from '../constants/theme';
import { useThemedStyles } from '../hooks/useThemedStyles';
import type { MainTabParamList } from '../navigation/types';
import { getHistoryRecords } from '../services/history';
import { listFollows } from '../services/follow';

type TabNav = BottomTabNavigationProp<MainTabParamList, 'Profile'>;

const FEATURES = [
  {
    icon: 'scan-outline' as const,
    title: 'AI 识物',
    desc: '拍照识别品牌、品类与属性',
  },
  {
    icon: 'git-compare-outline' as const,
    title: '跨平台比价',
    desc: '聚合多平台价格与购买建议',
  },
  {
    icon: 'trending-down-outline' as const,
    title: '降价提醒',
    desc: '订阅目标价，到价及时通知',
  },
];

export function ProfileScreen() {
  const { colors } = useTheme();
  const styles = useThemedStyles(createStyles);
  const tabNav = useNavigation<TabNav>();
  const [historyCount, setHistoryCount] = useState(0);
  const [alertCount, setAlertCount] = useState(0);

  const loadStats = useCallback(async () => {
    const [records, followList] = await Promise.all([
      getHistoryRecords(),
      listFollows(),
    ]);
    setHistoryCount(records.length);
    setAlertCount(followList.total);
  }, []);

  useFocusEffect(
    useCallback(() => {
      loadStats();
    }, [loadStats]),
  );

  return (
    <View style={styles.root}>
      <ScreenHeader variant="tab" title="我的" subtitle="设置与帮助" borderless />

      <ScrollView contentContainerStyle={styles.scroll} showsVerticalScrollIndicator={false}>
        {/* <View style={styles.hero}>
          <View style={styles.heroGlow} />
          <View style={styles.avatarRing}>
            <View style={styles.avatar}>
              <Ionicons name="sparkles" size={30} color={colors.primary} />
            </View>
          </View>
          <Text style={styles.heroName}>识物比价用户</Text>
          <Text style={styles.heroTagline}>拍一拍，识好物 · 比一比，买得值</Text>
        </View> */}

        <View style={styles.statsRow}>
          <Pressable
            style={({ pressed }) => [styles.statCard, pressed && styles.pressed]}
            onPress={() => tabNav.navigate('Home')}
          >
            <Text style={styles.statValue}>{historyCount}</Text>
            <Text style={styles.statLabel}>识别记录</Text>
          </Pressable>
          <View style={styles.statDivider} />
          <Pressable
            style={({ pressed }) => [styles.statCard, pressed && styles.pressed]}
            onPress={() => tabNav.navigate('PriceAlertTab')}
          >
            <Text style={styles.statValue}>{alertCount}</Text>
            <Text style={styles.statLabel}>降价订阅</Text>
          </Pressable>
        </View>

        <Text style={styles.sectionLabel}>关于应用</Text>
        <View style={styles.aboutCard}>
          <Text style={styles.aboutIntro}>
            智能识物比价助手，帮你从拍照到下单，做出更明智的购买决策。
          </Text>
          {FEATURES.map((feature, index) => (
            <View
              key={feature.title}
              style={[styles.featureRow, index < FEATURES.length - 1 && styles.featureRowBorder]}
            >
              <View style={styles.featureIcon}>
                <Ionicons name={feature.icon} size={20} color={colors.primary} />
              </View>
              <View style={styles.featureText}>
                <Text style={styles.featureTitle}>{feature.title}</Text>
                <Text style={styles.featureDesc}>{feature.desc}</Text>
              </View>
            </View>
          ))}
        </View>

        <Text style={styles.footer}>
          智能识物比价助手 · v{APP_VERSION}
        </Text>
      </ScrollView>
    </View>
  );
}

function createStyles(theme: AppTheme) {
  const { colors, heroAccent } = theme;
  return StyleSheet.create({
    root: {
      flex: 1,
      backgroundColor: colors.background,
    },
    scroll: {
      paddingHorizontal: spacing.md,
      paddingTop: spacing.sm,
      paddingBottom: spacing.xxl,
    },
    hero: {
      alignItems: 'center',
      backgroundColor: colors.surface,
      borderRadius: radius.lg,
      paddingVertical: spacing.xl,
      paddingHorizontal: spacing.lg,
      marginBottom: spacing.md,
      borderWidth: 1,
      borderColor: colors.border,
      overflow: 'hidden',
    },
    heroGlow: {
      position: 'absolute',
      top: -40,
      width: 200,
      height: 200,
      borderRadius: 100,
      backgroundColor: heroAccent,
      opacity: 0.55,
    },
    avatarRing: {
      padding: 3,
      borderRadius: radius.full,
      borderWidth: 2,
      borderColor: colors.primaryBorder,
      marginBottom: spacing.md,
    },
    avatar: {
      width: 72,
      height: 72,
      borderRadius: 36,
      backgroundColor: heroAccent,
      alignItems: 'center',
      justifyContent: 'center',
    },
    heroName: {
      fontSize: typography.subtitle,
      fontWeight: '800',
      color: colors.text,
      letterSpacing: -0.2,
    },
    heroTagline: {
      fontSize: typography.small,
      color: colors.textMuted,
      marginTop: spacing.xs,
      textAlign: 'center',
    },
    statsRow: {
      flexDirection: 'row',
      backgroundColor: colors.surface,
      borderRadius: radius.md,
      marginBottom: spacing.lg,
      borderWidth: 1,
      borderColor: colors.border,
      overflow: 'hidden',
    },
    statCard: {
      flex: 1,
      alignItems: 'center',
      paddingVertical: spacing.md,
    },
    statDivider: {
      width: StyleSheet.hairlineWidth,
      backgroundColor: colors.border,
      marginVertical: spacing.sm,
    },
    statValue: {
      fontSize: typography.title,
      fontWeight: '800',
      color: colors.primary,
      letterSpacing: -0.5,
    },
    statLabel: {
      fontSize: typography.small,
      color: colors.textMuted,
      marginTop: 2,
    },
    sectionLabel: {
      fontSize: typography.caption,
      fontWeight: '700',
      color: colors.textMuted,
      marginBottom: spacing.sm,
      letterSpacing: 0.5,
    },
    aboutCard: {
      backgroundColor: colors.surface,
      borderRadius: radius.md,
      padding: spacing.lg,
      borderWidth: 1,
      borderColor: colors.border,
      gap: spacing.md,
    },
    aboutIntro: {
      fontSize: typography.caption,
      color: colors.textSecondary,
      lineHeight: 20,
    },
    featureRow: {
      flexDirection: 'row',
      alignItems: 'flex-start',
      gap: spacing.md,
      paddingTop: spacing.sm,
    },
    featureRowBorder: {
      paddingBottom: spacing.sm,
      borderBottomWidth: StyleSheet.hairlineWidth,
      borderBottomColor: colors.border,
    },
    featureIcon: {
      width: 36,
      height: 36,
      borderRadius: radius.sm,
      backgroundColor: colors.primaryMuted,
      alignItems: 'center',
      justifyContent: 'center',
    },
    featureText: {
      flex: 1,
    },
    featureTitle: {
      fontSize: typography.caption,
      fontWeight: '700',
      color: colors.text,
    },
    featureDesc: {
      fontSize: typography.small,
      color: colors.textMuted,
      marginTop: 2,
      lineHeight: 18,
    },
    footer: {
      fontSize: typography.small,
      color: colors.textMuted,
      textAlign: 'center',
      marginTop: spacing.xl,
    },
    pressed: {
      opacity: 0.88,
    },
  });
}
