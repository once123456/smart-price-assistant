import { Ionicons } from '@expo/vector-icons';
import { useFocusEffect } from '@react-navigation/native';
import { useCallback, useEffect, useState } from 'react';
import {
  Alert,
  AppState,
  Pressable,
  ScrollView,
  StyleSheet,
  Text,
  View,
} from 'react-native';
import * as Device from 'expo-device';
import { EmptyState } from '../components/EmptyState';
import { ScreenHeader } from '../components/ScreenHeader';
import type { AppTheme } from '../contexts/ThemeContext';
import { useTheme } from '../contexts/ThemeContext';
import { radius, spacing, typography } from '../constants/theme';
import { useThemedStyles } from '../hooks/useThemedStyles';
import { useAppNavigation } from '../navigation/useAppNavigation';
import { followToProductItem, listFollows, removeFollow } from '../services/follow';
import { runPriceAlertCheck } from '../services/priceAlertMonitor';
import {
  getNotificationModeLabel,
  getPermissionStatus,
  isExpoGo,
  requestNotificationPermission,
  sendTestNotification,
} from '../services/notifications';
import type { FollowScope, PriceFollow } from '../types/follow';

const SCOPE_LABELS: Record<FollowScope, string> = {
  spu: '同款全网',
  sku: '当前报价',
  shop: '指定店铺',
};

function formatDate(iso: string | null | undefined): string {
  if (!iso) return '—';
  const d = new Date(iso);
  if (Number.isNaN(d.getTime())) return '—';
  return d.toLocaleDateString('zh-CN', {
    month: 'short',
    day: 'numeric',
    hour: '2-digit',
    minute: '2-digit',
  });
}

export function PriceAlertScreen() {
  const { colors } = useTheme();
  const styles = useThemedStyles(createStyles);
  const stackNav = useAppNavigation();
  const [alerts, setAlerts] = useState<PriceFollow[]>([]);
  const [loading, setLoading] = useState(true);
  const [permission, setPermission] = useState<string>('—');
  const [modeLabel, setModeLabel] = useState('');

  const refreshPermission = useCallback(async () => {
    const status = await getPermissionStatus();
    setPermission(status === 'granted' ? '已开启' : '未开启');
    setModeLabel(getNotificationModeLabel());
  }, []);

  const load = useCallback(async () => {
    setLoading(true);
    await refreshPermission();
    const { items } = await listFollows();
    setAlerts(items);
    setLoading(false);
  }, [refreshPermission]);

  useFocusEffect(
    useCallback(() => {
      load();
      void runPriceAlertCheck();
    }, [load]),
  );

  useEffect(() => {
    const sub = AppState.addEventListener('change', (state) => {
      if (state === 'active') {
        refreshPermission();
      }
    });
    return () => sub.remove();
  }, [refreshPermission]);

  const handleEnableNotifications = async () => {
    if (!Device.isDevice && !isExpoGo) {
      Alert.alert('提示', '当前环境无法开启通知，请在真机上使用。');
      return;
    }
    const ok = await requestNotificationPermission();
    await refreshPermission();
    if (ok) {
      Alert.alert('已开启', '通知权限已授予，可在商品详情页订阅降价提醒。');
    } else {
      Alert.alert('未授权', '请在系统设置中允许本应用发送通知。');
    }
  };

  const handleTestNotification = async () => {
    if (!Device.isDevice && !isExpoGo) {
      Alert.alert('提示', '当前环境无法测试通知，请在真机上使用。');
      return;
    }
    const result = await sendTestNotification();
    await refreshPermission();
    if (!result.ok) {
      Alert.alert('发送失败', '请先开启通知权限后再试。');
      return;
    }
    Alert.alert(
      '已发送',
      result.viaSystem
        ? '测试通知已推送到系统通知栏，请下拉查看。'
        : '测试通知已在应用内弹出（Expo Go 等环境使用应用内提醒）。',
    );
  };

  const handleEditAlert = (follow: PriceFollow) => {
    stackNav.navigate('PriceAlertSettings', {
      item: followToProductItem(follow),
      taskId: follow.taskId ?? 'detail',
      trend: null,
      existingFollow: follow,
    });
  };

  const handleCancelAlert = (follow: PriceFollow) => {
    const title = follow.title ?? follow.productId ?? '商品';
    Alert.alert('取消提醒', `确定不再关注「${title}」的降价？`, [
      { text: '保留', style: 'cancel' },
      {
        text: '取消订阅',
        style: 'destructive',
        onPress: async () => {
          await removeFollow({
            spuId: follow.spuId,
            scope: follow.scope,
            skuId: follow.skuId,
            productId: follow.productId ?? undefined,
          });
          await load();
        },
      },
    ]);
  };

  const openCamera = () => stackNav.navigate('Camera');

  return (
    <View style={styles.root}>
      <ScreenHeader
        variant="tab"
        title="降价提醒"
        subtitle={loading ? '加载中…' : `已订阅 ${alerts.length} 个商品`}
        borderless
      />

      <ScrollView
        contentContainerStyle={styles.scroll}
        showsVerticalScrollIndicator={false}
      >
        <View style={styles.statusCard}>
          <View style={styles.statusRow}>
            <Text style={styles.statusLabel}>通知权限</Text>
            <Text style={styles.statusValue}>{permission}</Text>
          </View>
          <View style={styles.statusDivider} />
          <View style={styles.statusRow}>
            <Text style={styles.statusLabel}>提醒方式</Text>
            <Text style={[styles.statusValue, styles.statusValueMuted]} numberOfLines={2}>
              {modeLabel || '—'}
            </Text>
          </View>
          {permission !== '已开启' ? (
            <Pressable
              style={({ pressed }) => [styles.actionBtn, pressed && styles.pressed]}
              onPress={handleEnableNotifications}
            >
              <Ionicons name="notifications-outline" size={18} color={colors.primary} />
              <Text style={styles.actionBtnText}>开启通知权限</Text>
            </Pressable>
          ) : null}
          <Pressable
            style={({ pressed }) => [styles.actionBtn, pressed && styles.pressed]}
            onPress={handleTestNotification}
          >
            <Ionicons name="paper-plane-outline" size={18} color={colors.primary} />
            <Text style={styles.actionBtnText}>发送测试通知</Text>
          </Pressable>
        </View>

        {!loading && alerts.length > 0 && (
          <>
            <View style={styles.toolbar}>
              <Ionicons name="pricetag" size={18} color={colors.primary} />
              <Text style={styles.toolbarText}>点击条目可修改目标价 · 在商品详情页可新增订阅</Text>
            </View>
            <View style={styles.alertList}>
              {alerts.map((item, index) => (
                <Pressable
                  key={`${item.id}-${item.scope}`}
                  onPress={() => handleEditAlert(item)}
                  style={({ pressed }) => [
                    styles.alertCard,
                    index < alerts.length - 1 && styles.alertDivider,
                    pressed && styles.pressed,
                  ]}
                >
                  <View style={styles.alertIcon}>
                    <Ionicons name="notifications" size={22} color={colors.primary} />
                  </View>
                  <View style={styles.alertBody}>
                    <Text style={styles.alertTitle} numberOfLines={2}>
                      {item.title ?? item.productId ?? '商品'}
                    </Text>
                    <View style={styles.tagRow}>
                      <View style={styles.scopeTag}>
                        <Text style={styles.scopeTagText}>
                          {SCOPE_LABELS[item.scope] ?? item.scope}
                        </Text>
                      </View>
                      <Text style={styles.alertTime}>{formatDate(item.createdAt)}</Text>
                    </View>
                    <View style={styles.priceRow}>
                      <Text style={styles.priceTarget}>
                        目标 ¥{item.targetPrice ?? '—'}
                      </Text>
                      <Text style={styles.priceCurrent}>
                        订阅时 ¥{item.anchorPrice}
                      </Text>
                    </View>
                  </View>
                  <Pressable
                    onPress={() => handleCancelAlert(item)}
                    hitSlop={8}
                    style={({ pressed }) => [styles.cancelBtn, pressed && styles.pressed]}
                  >
                    <Text style={styles.cancelText}>取消</Text>
                  </Pressable>
                </Pressable>
              ))}
            </View>
          </>
        )}

        {!loading && alerts.length === 0 && (
          <View style={styles.emptyWrap}>
            <EmptyState
              title="暂无降价订阅"
              message="在商品详情页开启降价提醒后，将显示在这里"
              actionLabel="去拍照识物"
              onAction={openCamera}
            />
          </View>
        )}
      </ScrollView>
    </View>
  );
}

function createStyles(theme: AppTheme) {
  const { colors } = theme;
  return StyleSheet.create({
    root: {
      flex: 1,
      backgroundColor: colors.background,
    },
    scroll: {
      padding: spacing.md,
      paddingBottom: spacing.xxl,
      flexGrow: 1,
    },
    statusCard: {
      backgroundColor: colors.surface,
      borderRadius: radius.md,
      borderWidth: 1,
      borderColor: colors.border,
      marginBottom: spacing.md,
      overflow: 'hidden',
    },
    statusRow: {
      flexDirection: 'row',
      justifyContent: 'space-between',
      alignItems: 'center',
      paddingHorizontal: spacing.md,
      paddingVertical: spacing.md,
      gap: spacing.md,
    },
    statusDivider: {
      height: StyleSheet.hairlineWidth,
      backgroundColor: colors.border,
    },
    statusLabel: {
      fontSize: typography.caption,
      color: colors.textMuted,
    },
    statusValue: {
      fontSize: typography.body,
      fontWeight: '600',
      color: colors.text,
    },
    statusValueMuted: {
      flex: 1,
      textAlign: 'right',
      fontSize: typography.small,
      fontWeight: '500',
    },
    actionBtn: {
      flexDirection: 'row',
      alignItems: 'center',
      justifyContent: 'center',
      gap: spacing.xs,
      paddingVertical: spacing.md,
      borderTopWidth: StyleSheet.hairlineWidth,
      borderTopColor: colors.border,
    },
    actionBtnText: {
      fontSize: typography.caption,
      fontWeight: '600',
      color: colors.primary,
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
    alertList: {
      backgroundColor: colors.surface,
      borderRadius: radius.md,
      borderWidth: 1,
      borderColor: colors.border,
      overflow: 'hidden',
    },
    alertCard: {
      flexDirection: 'row',
      alignItems: 'center',
      padding: spacing.md,
      gap: spacing.md,
    },
    alertDivider: {
      borderBottomWidth: StyleSheet.hairlineWidth,
      borderBottomColor: colors.border,
    },
    alertIcon: {
      width: 44,
      height: 44,
      borderRadius: radius.sm,
      backgroundColor: colors.primaryMuted,
      alignItems: 'center',
      justifyContent: 'center',
    },
    alertBody: {
      flex: 1,
      minWidth: 0,
    },
    alertTitle: {
      fontSize: typography.body,
      fontWeight: '600',
      color: colors.text,
    },
    tagRow: {
      flexDirection: 'row',
      alignItems: 'center',
      gap: spacing.sm,
      marginTop: 4,
    },
    scopeTag: {
      backgroundColor: colors.primaryMuted,
      paddingHorizontal: spacing.sm,
      paddingVertical: 2,
      borderRadius: radius.sm,
    },
    scopeTagText: {
      fontSize: typography.small,
      color: colors.primary,
      fontWeight: '600',
    },
    alertTime: {
      fontSize: typography.small,
      color: colors.textMuted,
    },
    priceRow: {
      flexDirection: 'row',
      gap: spacing.md,
      marginTop: spacing.xs,
    },
    priceTarget: {
      fontSize: typography.small,
      fontWeight: '700',
      color: colors.success,
    },
    priceCurrent: {
      fontSize: typography.small,
      color: colors.textSecondary,
    },
    cancelBtn: {
      paddingHorizontal: spacing.sm,
      paddingVertical: spacing.xs,
    },
    cancelText: {
      fontSize: typography.small,
      color: colors.error,
      fontWeight: '600',
    },
    emptyWrap: {
      paddingTop: spacing.lg,
    },
    pressed: {
      opacity: 0.9,
    },
  });
}
