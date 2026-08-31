import { Ionicons } from '@expo/vector-icons';
import { useFocusEffect, useNavigation } from '@react-navigation/native';
import type { BottomTabNavigationProp } from '@react-navigation/bottom-tabs';
import { useCallback, useState } from 'react';
import {
  Pressable,
  RefreshControl,
  ScrollView,
  StyleSheet,
  Text,
  View,
} from 'react-native';
import { HistoryItem } from '../components/HistoryItem';
import {
  HOME_RECOMMEND_TASK_ID,
  PersonalizedRankSection,
} from '../components/PersonalizedRankSection';
import { ScreenHeader } from '../components/ScreenHeader';
import type { AppTheme } from '../contexts/ThemeContext';
import { useTheme } from '../contexts/ThemeContext';
import { radius, spacing, typography } from '../constants/theme';
import { useThemedStyles } from '../hooks/useThemedStyles';
import type { MainTabParamList } from '../navigation/types';
import { useAppNavigation } from '../navigation/useAppNavigation';
import { getHistoryRecords } from '../services/history';
import { runPriceAlertCheck } from '../services/priceAlertMonitor';
import type { HistoryRecord } from '../types/history';

type TabNav = BottomTabNavigationProp<MainTabParamList, 'Home'>;

function getFeatures(colors: AppTheme['colors']) {
  return [
    {
      id: 'scan',
      title: '拍照识物',
      subtitle: '对准商品拍摄',
      icon: 'scan-outline' as const,
      color: colors.primary,
      action: 'camera' as const,
    },
    {
      id: 'alert',
      title: '降价提醒',
      subtitle: '订阅与通知管理',
      icon: 'notifications-outline' as const,
      color: colors.accent,
      action: 'alerts' as const,
    },
  ];
}

export function HomeScreen() {
  const { colors } = useTheme();
  const styles = useThemedStyles(createStyles);
  const features = getFeatures(colors);
  const tabNav = useNavigation<TabNav>();
  const stackNav = useAppNavigation();
  const [records, setRecords] = useState<HistoryRecord[]>([]);
  const [loading, setLoading] = useState(true);
  const [refreshing, setRefreshing] = useState(false);
  const [rankRefreshKey, setRankRefreshKey] = useState(0);

  const loadRecords = useCallback(async (isRefresh = false) => {
    if (isRefresh) {
      setRefreshing(true);
    } else {
      setLoading(true);
    }
    try {
      const data = await getHistoryRecords();
      setRecords(data);
      setRankRefreshKey((k) => k + 1);
    } finally {
      if (isRefresh) {
        setRefreshing(false);
      } else {
        setLoading(false);
      }
    }
  }, []);

  const onRefresh = useCallback(() => {
    void loadRecords(true);
    void runPriceAlertCheck({ force: true });
  }, [loadRecords]);

  useFocusEffect(
    useCallback(() => {
      loadRecords();
      void runPriceAlertCheck();
    }, [loadRecords]),
  );

  const handleFeature = (action: (typeof features)[number]['action']) => {
    if (action === 'camera') {
      stackNav.navigate('Camera');
      return;
    }
    tabNav.navigate('PriceAlertTab');
  };

  return (
    <View style={styles.root}>
      <ScreenHeader
        variant="tab"
        title="智能识物比价"
        subtitle="底部中间按钮可快速拍照"
        borderless
      />

      <ScrollView
        style={styles.scrollView}
        contentContainerStyle={styles.scroll}
        showsVerticalScrollIndicator={false}
        alwaysBounceVertical
        refreshControl={
          <RefreshControl
            refreshing={refreshing}
            onRefresh={onRefresh}
            tintColor={colors.primary}
            colors={[colors.primary]}
          />
        }
      >
        <Pressable
          style={({ pressed }) => [styles.banner, pressed && styles.pressed]}
          onPress={() => stackNav.navigate('Camera')}
        >
          <View style={styles.bannerIcon}>
            <Ionicons name="sparkles" size={28} color={colors.primary} />
          </View>
          <View style={styles.bannerText}>
            <Text style={styles.bannerTitle}>拍一拍，识好物</Text>
            <Text style={styles.bannerSub}>AI 识别属性 · 全网比价 · 购买建议</Text>
          </View>
          <Ionicons name="chevron-forward" size={22} color={colors.textMuted} />
        </Pressable>

        <Text style={styles.sectionLabel}>常用功能</Text>
        <View style={styles.featureGrid}>
          {features.map((item) => (
            <Pressable
              key={item.id}
              style={({ pressed }) => [styles.featureCard, pressed && styles.pressed]}
              onPress={() => handleFeature(item.action)}
            >
              <View style={[styles.featureIcon, { backgroundColor: `${item.color}22` }]}>
                <Ionicons name={item.icon} size={26} color={item.color} />
              </View>
              <Text style={styles.featureTitle}>{item.title}</Text>
              <Text style={styles.featureSub} numberOfLines={1}>
                {item.subtitle}
              </Text>
            </Pressable>
          ))}
        </View>

        <PersonalizedRankSection
          refreshKey={rankRefreshKey}
          onItemPress={(item) =>
            stackNav.navigate('ProductDetail', {
              item,
              taskId: HOME_RECOMMEND_TASK_ID,
            })
          }
        />

        <View style={styles.recentHead}>
          <Text style={styles.sectionLabel}>
            最近识别{!loading && records.length > 0 ? ` · ${records.length} 条` : ''}
          </Text>
        </View>

        {!loading && records.length > 0 && (
          <View style={styles.toolbar}>
            <Ionicons name="folder-open-outline" size={18} color={colors.primary} />
            <Text style={styles.toolbarText}>点击记录可重新查看识别结果</Text>
          </View>
        )}

        {loading ? null : records.length === 0 ? (
          <View style={styles.recentEmpty}>
            <Ionicons name="images-outline" size={40} color={colors.textMuted} />
            <Text style={styles.recentEmptyText}>暂无记录，点击底部拍照开始</Text>
          </View>
        ) : (
          <View style={styles.recentList}>
            {records.map((record, index) => (
              <HistoryItem
                key={record.id}
                record={record}
                variant="list"
                showDivider={index < records.length - 1}
                onPress={() =>
                  stackNav.navigate('RecognitionResult', {
                    taskId: record.taskId,
                    imageUri: record.imageUri,
                  })
                }
              />
            ))}
          </View>
        )}

        {!loading && records.length > 0 && (
          <Pressable
            style={({ pressed }) => [styles.footerBtn, pressed && styles.pressed]}
            onPress={() => stackNav.navigate('Camera')}
          >
            <Ionicons name="camera-outline" size={20} color={colors.primary} />
            <Text style={styles.footerBtnText}>继续拍照识物</Text>
          </Pressable>
        )}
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
  scrollView: {
    flex: 1,
    backgroundColor: colors.background,
  },
  scroll: {
    paddingHorizontal: spacing.md,
    paddingTop: spacing.sm,
    paddingBottom: spacing.xxl,
  },
  banner: {
    flexDirection: 'row',
    alignItems: 'center',
    backgroundColor: colors.surface,
    borderRadius: radius.lg,
    padding: spacing.md,
    marginBottom: spacing.lg,
    borderWidth: 1,
    borderColor: colors.border,
    gap: spacing.md,
  },
  bannerIcon: {
    width: 52,
    height: 52,
    borderRadius: radius.md,
    backgroundColor: heroAccent,
    alignItems: 'center',
    justifyContent: 'center',
  },
  bannerTitle: {
    fontSize: typography.subtitle,
    fontWeight: '700',
    color: colors.text,
  },
  bannerSub: {
    fontSize: typography.small,
    color: colors.textMuted,
    marginTop: 4,
  },
  bannerText: {
    flex: 1,
    minWidth: 0,
  },
  sectionLabel: {
    fontSize: typography.caption,
    fontWeight: '700',
    color: colors.textMuted,
    marginBottom: spacing.sm,
    letterSpacing: 0.5,
  },
  featureGrid: {
    flexDirection: 'row',
    flexWrap: 'wrap',
    justifyContent: 'space-between',
    marginBottom: spacing.lg,
  },
  featureCard: {
    width: '48%',
    backgroundColor: colors.surface,
    borderRadius: radius.md,
    padding: spacing.md,
    marginBottom: spacing.sm,
    borderWidth: 1,
    borderColor: colors.border,
  },
  featureIcon: {
    width: 44,
    height: 44,
    borderRadius: radius.md,
    alignItems: 'center',
    justifyContent: 'center',
    marginBottom: spacing.sm,
  },
  featureTitle: {
    fontSize: typography.body,
    fontWeight: '700',
    color: colors.text,
  },
  featureSub: {
    fontSize: typography.small,
    color: colors.textMuted,
    marginTop: 2,
  },
  recentHead: {
    marginBottom: spacing.xs,
  },
  toolbar: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: spacing.sm,
    marginBottom: spacing.sm,
    paddingHorizontal: spacing.md,
    paddingVertical: spacing.sm,
    backgroundColor: colors.primaryMuted,
    borderRadius: radius.sm,
  },
  toolbarText: {
    flex: 1,
    fontSize: typography.small,
    color: colors.textSecondary,
  },
  recentEmpty: {
    alignItems: 'center',
    paddingVertical: spacing.xl,
    backgroundColor: colors.surface,
    borderRadius: radius.md,
    borderWidth: 1,
    borderColor: colors.border,
    gap: spacing.sm,
  },
  recentEmptyText: {
    fontSize: typography.caption,
    color: colors.textMuted,
  },
  recentList: {
    backgroundColor: colors.surface,
    borderRadius: radius.md,
    borderWidth: 1,
    borderColor: colors.border,
    overflow: 'hidden',
    marginBottom: spacing.md,
  },
  footerBtn: {
    flexDirection: 'row',
    alignItems: 'center',
    justifyContent: 'center',
    gap: spacing.sm,
    paddingVertical: spacing.md,
    borderRadius: radius.md,
    borderWidth: 1,
    borderColor: colors.primary,
    backgroundColor: colors.primarySoft,
  },
  footerBtnText: {
    fontSize: typography.body,
    fontWeight: '600',
    color: colors.primary,
  },
  pressed: {
    opacity: 0.9,
  },
  });
}
