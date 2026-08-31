import { RouteProp, useNavigation, useRoute } from '@react-navigation/native';
import type { NativeStackNavigationProp } from '@react-navigation/native-stack';
import { useCallback, useMemo, useState } from 'react';
import {
  Alert,
  Pressable,
  ScrollView,
  StyleSheet,
  Text,
  TextInput,
  View,
} from 'react-native';
import { SafeAreaView } from 'react-native-safe-area-context';
import { AppImage } from '../components/AppImage';
import { PrimaryButton } from '../components/PrimaryButton';
import { ScreenHeader } from '../components/ScreenHeader';
import type { AppTheme } from '../contexts/ThemeContext';
import { useTheme } from '../contexts/ThemeContext';
import { radius, spacing, typography } from '../constants/theme';
import {
  resolveProductPlatformLabel,
  resolveProductShopLabel,
} from '../constants/platforms';
import { useThemedStyles } from '../hooks/useThemedStyles';
import type { RootStackParamList } from '../navigation/types';
import {
  computeTargetPrice,
  parseSkuId,
  removeFollow,
  resolveFollowContext,
  resolveSpuId,
  upsertFollow,
} from '../services/follow';
import { requestNotificationPermission } from '../services/notifications';
import type { FollowScope, FollowUpsertPayload } from '../types/follow';
import { getProductImages } from '../utils/productImages';

type Nav = NativeStackNavigationProp<RootStackParamList>;
type Route = RouteProp<RootStackParamList, 'PriceAlertSettings'>;

const SCOPE_OPTIONS: { key: FollowScope; label: string; enabled: boolean }[] = [
  { key: 'spu', label: '同款全网', enabled: true },
  { key: 'sku', label: '当前报价', enabled: true },
  { key: 'shop', label: '指定店铺', enabled: false },
];

export function PriceAlertSettingsScreen() {
  const { colors } = useTheme();
  const styles = useThemedStyles(createStyles);
  const navigation = useNavigation<Nav>();
  const route = useRoute<Route>();
  const { item, taskId, trend, draft, existingFollow } = route.params;

  const followContext = useMemo(() => resolveFollowContext(item), [item]);
  const spuId = existingFollow?.spuId ?? resolveSpuId(item);
  const skuId = parseSkuId(item.id);
  const lowestPrice = trend?.lowestPrice ?? item.historyLowPrice ?? item.price;
  const currentPrice = trend?.currentPrice ?? item.price;

  const [scope, setScope] = useState<FollowScope>(
    draft?.scope ?? existingFollow?.scope ?? followContext.defaultScope,
  );
  const [targetPrice, setTargetPrice] = useState(
    String(
      draft?.targetPrice ??
        existingFollow?.targetPrice ??
        computeTargetPrice(lowestPrice, currentPrice),
    ),
  );
  const [saving, setSaving] = useState(false);
  const [isFollowing, setIsFollowing] = useState(!!existingFollow);

  const shopLabel = resolveProductShopLabel(item);
  const platformLabel = resolveProductPlatformLabel(item);

  const scopeHint =
    scope === 'spu'
      ? '任一渠道最低价降至目标价时通知您'
      : scope === 'sku'
        ? '仅当前店铺报价降至目标价时通知您'
        : '即将推出';

  const quickTargets = useMemo(() => {
    const low = lowestPrice > 0 ? lowestPrice : currentPrice;
    return [
      { label: '98% 最低', value: Math.round(low * 0.98) },
      { label: '95% 最低', value: Math.round(low * 0.95) },
    ];
  }, [lowestPrice, currentPrice]);

  const handleSave = useCallback(async () => {
    const parsed = parseInt(targetPrice, 10);
    if (!Number.isFinite(parsed) || parsed <= 0) {
      Alert.alert('提示', '请输入有效的目标价');
      return;
    }
    if (scope === 'sku' && skuId == null) {
      Alert.alert('提示', '无法解析当前 SKU');
      return;
    }
    if (!spuId && !item.id) {
      Alert.alert('提示', '无法识别商品，请从商品详情页重新设置');
      return;
    }

    setSaving(true);
    try {
      await requestNotificationPermission();
      const payload: FollowUpsertPayload = {
        spuId: spuId || existingFollow?.spuId || '',
        scope,
        skuId: scope === 'sku' ? skuId : null,
        productId: item.id,
        taskId,
        title: item.title,
        targetPrice: parsed,
        anchorPrice: currentPrice,
      };
      const saved = await upsertFollow(payload);
      setIsFollowing(true);
      setTargetPrice(String(saved.targetPrice ?? parsed));
      const title = existingFollow || isFollowing ? '已保存' : '降价提醒已开启';
      Alert.alert(title, `目标价 ¥${saved.targetPrice ?? parsed}，${scopeHint}`, [
        { text: '好的', onPress: () => navigation.goBack() },
      ]);
    } catch (e) {
      Alert.alert('保存失败', e instanceof Error ? e.message : '请稍后重试');
    } finally {
      setSaving(false);
    }
  }, [
    targetPrice,
    scope,
    skuId,
    spuId,
    item,
    taskId,
    currentPrice,
    scopeHint,
    navigation,
    existingFollow,
    isFollowing,
  ]);

  const handleRemove = useCallback(async () => {
    Alert.alert('关闭提醒', '确定取消该商品的降价提醒？', [
      { text: '保留', style: 'cancel' },
      {
        text: '关闭提醒',
        style: 'destructive',
        onPress: async () => {
          setSaving(true);
          try {
            const activeScope = existingFollow?.scope ?? scope;
            const activeSku =
              activeScope === 'sku'
                ? (existingFollow?.skuId ?? skuId)
                : null;
            await removeFollow({
              spuId,
              scope: activeScope,
              skuId: activeSku,
              productId: item.id,
            });
            setIsFollowing(false);
            navigation.goBack();
          } catch (e) {
            Alert.alert('操作失败', e instanceof Error ? e.message : '请稍后重试');
          } finally {
            setSaving(false);
          }
        },
      },
    ]);
  }, [existingFollow, scope, skuId, spuId, item.id, navigation]);

  return (
    <SafeAreaView style={styles.safe} edges={['left', 'right', 'bottom']}>
      <ScreenHeader title="降价提醒设置" onBack={() => navigation.goBack()} />
      <ScrollView
        contentContainerStyle={styles.scroll}
        showsVerticalScrollIndicator={false}
        keyboardShouldPersistTaps="handled"
      >
        <View style={styles.card}>
          <View style={styles.productRow}>
            <AppImage
              uri={getProductImages(item)[0]}
              style={styles.thumb}
              resizeMode="cover"
            />
            <View style={styles.productInfo}>
              <Text style={styles.title} numberOfLines={2}>
                {item.title}
              </Text>
              <Text style={styles.meta}>
                当前 ¥{currentPrice} · 30天最低 ¥{lowestPrice}
              </Text>
            </View>
          </View>
        </View>

        <Text style={styles.sectionLabel}>提醒范围</Text>
        <View style={styles.segmentRow}>
          {SCOPE_OPTIONS.map((opt) => (
            <Pressable
              key={opt.key}
              disabled={!opt.enabled}
              onPress={() => opt.enabled && setScope(opt.key)}
              style={({ pressed }) => [
                styles.segment,
                scope === opt.key && styles.segmentOn,
                !opt.enabled && styles.segmentDisabled,
                pressed && opt.enabled && styles.pressed,
              ]}
            >
              <Text
                style={[
                  styles.segmentText,
                  scope === opt.key && styles.segmentTextOn,
                  !opt.enabled && styles.segmentTextDisabled,
                ]}
              >
                {opt.label}
                {!opt.enabled ? '\n即将推出' : ''}
              </Text>
            </Pressable>
          ))}
        </View>
        <Text style={styles.hint}>{scopeHint}</Text>
        {scope === 'sku' && shopLabel ? (
          <Text style={styles.hint}>店铺：{shopLabel}（{platformLabel}）</Text>
        ) : null}

        <Text style={styles.sectionLabel}>目标价</Text>
        <View style={styles.inputRow}>
          <Text style={styles.currency}>¥</Text>
          <TextInput
            style={styles.input}
            value={targetPrice}
            onChangeText={setTargetPrice}
            keyboardType="number-pad"
            placeholder="输入目标价"
            placeholderTextColor={colors.textMuted}
          />
        </View>
        <View style={styles.chipRow}>
          {quickTargets.map((chip) => (
            <Pressable
              key={chip.label}
              onPress={() => setTargetPrice(String(chip.value))}
              style={({ pressed }) => [styles.chip, pressed && styles.pressed]}
            >
              <Text style={styles.chipText}>
                {chip.label} ¥{chip.value}
              </Text>
            </Pressable>
          ))}
        </View>

        <PrimaryButton
          title={isFollowing ? '保存修改' : '保存并开启提醒'}
          onPress={handleSave}
          loading={saving}
          style={styles.primaryBtn}
        />
        {isFollowing ? (
          <PrimaryButton
            title="关闭提醒"
            variant="outline"
            onPress={handleRemove}
            disabled={saving}
            style={styles.secondaryBtn}
          />
        ) : null}
      </ScrollView>
    </SafeAreaView>
  );
}

function createStyles(theme: AppTheme) {
  const { colors } = theme;
  return StyleSheet.create({
    safe: {
      flex: 1,
      backgroundColor: colors.background,
    },
    scroll: {
      padding: spacing.lg,
      paddingBottom: spacing.xxl,
    },
    card: {
      backgroundColor: colors.surface,
      borderRadius: radius.lg,
      padding: spacing.lg,
      borderWidth: 1,
      borderColor: colors.border,
      marginBottom: spacing.lg,
    },
    productRow: {
      flexDirection: 'row',
      gap: spacing.md,
    },
    thumb: {
      width: 64,
      height: 64,
      borderRadius: radius.sm,
      backgroundColor: colors.border,
    },
    productInfo: {
      flex: 1,
    },
    title: {
      fontSize: typography.body,
      fontWeight: '600',
      color: colors.text,
    },
    meta: {
      fontSize: typography.small,
      color: colors.textMuted,
      marginTop: spacing.xs,
    },
    sectionLabel: {
      fontSize: typography.caption,
      fontWeight: '600',
      color: colors.textMuted,
      marginBottom: spacing.sm,
    },
    segmentRow: {
      flexDirection: 'row',
      gap: spacing.sm,
      marginBottom: spacing.sm,
    },
    segment: {
      flex: 1,
      paddingVertical: spacing.md,
      paddingHorizontal: spacing.sm,
      borderRadius: radius.md,
      borderWidth: 1,
      borderColor: colors.border,
      backgroundColor: colors.surface,
      alignItems: 'center',
    },
    segmentOn: {
      borderColor: colors.primary,
      backgroundColor: colors.primaryMuted,
    },
    segmentDisabled: {
      opacity: 0.45,
    },
    segmentText: {
      fontSize: typography.small,
      color: colors.textSecondary,
      textAlign: 'center',
      lineHeight: 18,
    },
    segmentTextOn: {
      color: colors.primary,
      fontWeight: '700',
    },
    segmentTextDisabled: {
      color: colors.textMuted,
    },
    hint: {
      fontSize: typography.small,
      color: colors.textMuted,
      marginBottom: spacing.lg,
      lineHeight: 18,
    },
    inputRow: {
      flexDirection: 'row',
      alignItems: 'center',
      backgroundColor: colors.surface,
      borderRadius: radius.md,
      borderWidth: 1,
      borderColor: colors.border,
      paddingHorizontal: spacing.md,
      marginBottom: spacing.sm,
    },
    currency: {
      fontSize: typography.subtitle,
      fontWeight: '700',
      color: colors.text,
      marginRight: spacing.xs,
    },
    input: {
      flex: 1,
      fontSize: typography.subtitle,
      fontWeight: '600',
      color: colors.text,
      paddingVertical: spacing.md,
    },
    chipRow: {
      flexDirection: 'row',
      flexWrap: 'wrap',
      gap: spacing.sm,
      marginBottom: spacing.xl,
    },
    chip: {
      paddingHorizontal: spacing.md,
      paddingVertical: spacing.sm,
      borderRadius: radius.full,
      backgroundColor: colors.primaryMuted,
    },
    chipText: {
      fontSize: typography.small,
      color: colors.primary,
      fontWeight: '600',
    },
    primaryBtn: {
      marginBottom: spacing.md,
    },
    secondaryBtn: {},
    pressed: {
      opacity: 0.9,
    },
  });
}
