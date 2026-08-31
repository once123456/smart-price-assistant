import { Ionicons } from '@expo/vector-icons';
import { RouteProp, useFocusEffect, useNavigation, useRoute } from '@react-navigation/native';
import type { NativeStackNavigationProp } from '@react-navigation/native-stack';
import { useCallback, useEffect, useState, type ReactNode } from 'react';
import {
  Alert,
  Pressable,
  ScrollView,
  StyleSheet,
  Text,
  View,
} from 'react-native';
import { SafeAreaView } from 'react-native-safe-area-context';
import { ProductImageCarousel } from '../components/ProductImageCarousel';
import { LoadingOverlay } from '../components/LoadingOverlay';
import { PriceAlertConfirmSheet } from '../components/PriceAlertConfirmSheet';
import { PriceAlertRow } from '../components/PriceAlertRow';
import { PriceTrendChart } from '../components/PriceTrendChart';
import { PurchaseStepsFlow } from '../components/PurchaseStepsFlow';
import { CaptureFlowHeaderRight } from '../components/CaptureFlowHomeButton';
import { ScreenHeader } from '../components/ScreenHeader';
import { SectionHeader } from '../components/SectionHeader';
import type { AppTheme } from '../contexts/ThemeContext';
import { useTheme } from '../contexts/ThemeContext';
import { radius, spacing, typography } from '../constants/theme';
import {
  platformKeyFromLabel,
  resolveProductPlatformLabel,
  resolveProductShopLabel,
} from '../constants/platforms';
import { shouldShowProductDescription } from '../utils/productText';
import { useThemedStyles } from '../hooks/useThemedStyles';
import type { RootStackParamList } from '../navigation/types';
import {
  computeTargetPrice,
  parseSkuId,
  removeFollow,
  resolveActiveFollowForProduct,
  resolveFollowContext,
  upsertFollow,
} from '../services/follow';
import { requestNotificationPermission } from '../services/notifications';
import { fetchPriceTrend } from '../services/priceTrend';
import { fetchPurchaseDecision } from '../services/purchasePlan';
import type { PriceFollow } from '../types/follow';
import type { PriceTrendResponse } from '../types/priceTrend';
import type { ProductItem } from '../types/product';
import type { BestOfferSummary, PurchaseDecision } from '../types/purchasePlan';
import { getProductImages } from '../utils/productImages';
import { openShopUrl } from '../utils/productMedia';

type Nav = NativeStackNavigationProp<RootStackParamList>;
type Route = RouteProp<RootStackParamList, 'ProductDetail'>;

function formatCategoryLine(item: ProductItem): string {
  return [item.categoryL1, item.categoryL2, item.categoryL3]
    .filter((s) => (s || '').trim())
    .join(' · ');
}

function formatSales(sales?: number): string {
  if (sales == null) return '—';
  if (sales >= 10000) return `${(sales / 10000).toFixed(1)}万+`;
  if (sales >= 1000) return `${(sales / 1000).toFixed(1)}k+`;
  return `${sales}`;
}

function DetailSection({
  title,
  children,
}: {
  title: string;
  children: ReactNode;
}) {
  const styles = useThemedStyles(createStyles);
  return (
    <View style={styles.section}>
      <SectionHeader title={title} size="sm" style={styles.sectionHead} />
      <View style={styles.sectionBody}>{children}</View>
    </View>
  );
}

export function ProductDetailScreen() {
  const { colors } = useTheme();
  const styles = useThemedStyles(createStyles);
  const navigation = useNavigation<Nav>();
  const route = useRoute<Route>();
  const { item, taskId: routeTaskId } = route.params;
  const taskId = routeTaskId ?? 'detail';

  const [trend, setTrend] = useState<PriceTrendResponse | null>(null);
  const [purchaseDecision, setPurchaseDecision] = useState<PurchaseDecision | null>(null);
  const [bestOfferSummary, setBestOfferSummary] = useState<BestOfferSummary | null>(null);
  const [loading, setLoading] = useState(true);
  const [activeFollow, setActiveFollow] = useState<PriceFollow | null>(null);
  const [alertLoading, setAlertLoading] = useState(false);
  const [sheetVisible, setSheetVisible] = useState(false);

  const followContext = resolveFollowContext(item);
  const lowestRef =
    trend?.lowestPrice ?? item.historyLowPrice ?? item.price;
  const currentRef = trend?.currentPrice ?? item.price;
  const targetPrice = computeTargetPrice(lowestRef, currentRef);
  const alertEnabled = activeFollow !== null;
  const displayTargetPrice = activeFollow?.targetPrice ?? targetPrice;

  const savedAmount =
    item.originalPrice != null && item.originalPrice > item.price
      ? Math.round((item.originalPrice - item.price) * 100) / 100
      : 0;
  const discountZhe =
    item.originalPrice != null && item.originalPrice > item.price
      ? ((item.price / item.originalPrice) * 10).toFixed(1)
      : null;
  const platformLabel = resolveProductPlatformLabel(item);
  const shopLabel = resolveProductShopLabel(item);

  const load = useCallback(async () => {
    setLoading(true);
    try {
      const trendRes = await fetchPriceTrend(taskId, item.id, item.title);
      setTrend(trendRes);
      const planRes = await fetchPurchaseDecision(taskId, item, trendRes);
      setPurchaseDecision(planRes.decision ?? null);
      setBestOfferSummary(planRes.bestOfferSummary ?? null);
      const follow = await resolveActiveFollowForProduct(item);
      setActiveFollow(follow);
    } catch {
      setTrend(null);
      setPurchaseDecision(null);
      setBestOfferSummary(null);
    } finally {
      setLoading(false);
    }
  }, [taskId, item, followContext.defaultScope, followContext.spuId]);

  useEffect(() => {
    load();
  }, [load]);

  const refreshFollowStatus = useCallback(async () => {
    try {
      const follow = await resolveActiveFollowForProduct(item);
      setActiveFollow(follow);
    } catch {
      // 保持当前展示
    }
  }, [item]);

  useFocusEffect(
    useCallback(() => {
      void refreshFollowStatus();
    }, [refreshFollowStatus]),
  );

  const handleRemoveFollow = useCallback(async () => {
    if (!activeFollow) return;
    setAlertLoading(true);
    try {
      await removeFollow({
        spuId: activeFollow.spuId,
        scope: activeFollow.scope,
        skuId: activeFollow.skuId,
        productId: item.id,
      });
      setActiveFollow(null);
    } catch (e) {
      Alert.alert('操作失败', e instanceof Error ? e.message : '请稍后重试');
    } finally {
      setAlertLoading(false);
    }
  }, [activeFollow, item.id]);

  const openPriceAlertFlow = useCallback(() => {
    if (alertLoading) return;
    if (alertEnabled && activeFollow) {
      Alert.alert('已开启降价提醒', `目标价 ¥${displayTargetPrice}`, [
        { text: '关闭提醒', style: 'destructive', onPress: () => void handleRemoveFollow() },
        {
          text: '管理',
          onPress: () =>
            navigation.navigate('PriceAlertSettings', {
              item,
              taskId,
              trend,
              existingFollow: activeFollow,
            }),
        },
        { text: '知道了', style: 'cancel' },
      ]);
      return;
    }
    setSheetVisible(true);
  }, [
    alertLoading,
    alertEnabled,
    activeFollow,
    displayTargetPrice,
    handleRemoveFollow,
    navigation,
    item,
    taskId,
    trend,
  ]);

  const handleConfirmAlert = useCallback(async () => {
    setAlertLoading(true);
    try {
      await requestNotificationPermission();
      const follow = await upsertFollow({
        spuId: followContext.spuId,
        scope: followContext.defaultScope,
        skuId:
          followContext.defaultScope === 'sku' ? parseSkuId(item.id) : null,
        productId: item.id,
        taskId,
        title: item.title,
        targetPrice,
        anchorPrice: currentRef,
      });
      setActiveFollow(follow);
      setSheetVisible(false);
      Alert.alert('降价提醒已开启', `目标价 ¥${follow.targetPrice ?? targetPrice}`);
    } catch (e) {
      Alert.alert('开启失败', e instanceof Error ? e.message : '请稍后重试');
    } finally {
      setAlertLoading(false);
    }
  }, [
    followContext,
    item,
    taskId,
    targetPrice,
    currentRef,
  ]);

  const handleMoreSettings = useCallback(() => {
    setSheetVisible(false);
    navigation.navigate('PriceAlertSettings', {
      item,
      taskId,
      trend,
      draft: {
        scope: followContext.defaultScope,
        targetPrice,
      },
    });
  }, [navigation, item, taskId, trend, followContext.defaultScope, targetPrice]);

  const forecastHint =
    trend?.forecastPoints?.length &&
    (trend.forecastPoints[trend.forecastPoints.length - 1]?.price ?? currentRef) <
      currentRef
      ? '走势有望继续下探'
      : undefined;

  const handleOpenShop = useCallback(() => {
    void openShopUrl(item.url);
  }, [item.url]);

  return (
    <SafeAreaView style={styles.safe} edges={['left', 'right', 'bottom']}>
      <ScreenHeader
        title="商品详情"
        onBack={() => navigation.goBack()}
        rightAction={<CaptureFlowHeaderRight />}
      />
      <ScrollView
        style={styles.scroll}
        contentContainerStyle={styles.scrollContent}
        showsVerticalScrollIndicator={false}
      >
        <ProductImageCarousel
          images={getProductImages(item)}
          variant="hero"
        />

        {/* 价格 + 标题主信息区（淘宝详情首屏） */}
        <View style={styles.mainCard}>
          <View style={styles.priceBlock}>
            <View style={styles.priceMainRow}>
              <Text style={styles.priceSymbol}>¥</Text>
              <Text style={styles.price}>{item.price}</Text>
              {savedAmount > 0 && (
                <View style={styles.promoTag}>
                  <Text style={styles.promoTagText}>
                    省¥{savedAmount.toFixed(2)}
                    {discountZhe ? ` · ${discountZhe}折` : ''}
                  </Text>
                </View>
              )}
            </View>
            {item.originalPrice != null && item.originalPrice > item.price && (
              <Text style={styles.original}>¥{item.originalPrice}</Text>
            )}
          </View>

          <Text style={styles.title}>{item.title}</Text>

          {shouldShowProductDescription(item.description) ? (
            <Text style={styles.subtitle} numberOfLines={2}>
              {item.description}
            </Text>
          ) : null}

          {formatCategoryLine(item) ? (
            <Text style={styles.categoryLine} numberOfLines={2}>
              {formatCategoryLine(item)}
            </Text>
          ) : null}

          {(item.brand || '').trim() ? (
            <Text style={styles.brandLine}>品牌：{item.brand}</Text>
          ) : null}

          {(item.tags?.length ?? 0) > 0 && (
            <ScrollView
              horizontal
              showsHorizontalScrollIndicator={false}
              contentContainerStyle={styles.tagScroll}
            >
              {(item.tags ?? []).map((tag) => (
                <View key={tag} style={styles.tag}>
                  <Text style={styles.tagText}>{tag}</Text>
                </View>
              ))}
            </ScrollView>
          )}

          <View style={styles.metricsRow}>
            <MetricItem label="已售" value={formatSales(item.sales)} />
            <View style={styles.metricDivider} />
            <MetricItem
              label="好评"
              value={item.rating != null ? `${item.rating.toFixed(1)}` : '—'}
            />
            <View style={styles.metricDivider} />
            <MetricItem
              label="历史低价"
              value={
                item.historyLowPrice != null ? `¥${item.historyLowPrice}` : '—'
              }
              highlight
            />
          </View>
        </View>

        {/* 店铺行 */}
        <Pressable
          onPress={handleOpenShop}
          style={({ pressed }) => [styles.shopCard, pressed && styles.pressed]}
          accessibilityRole="link"
          accessibilityLabel="进入店铺"
        >
          <View style={styles.shopLeft}>
            <View style={styles.shopIcon}>
              <Ionicons name="storefront-outline" size={20} color={colors.primary} />
            </View>
            <View style={styles.shopInfo}>
              <Text style={styles.shopName}>{shopLabel ?? platformLabel}</Text>
              {shopLabel ? (
                <Text style={styles.shopSub}>{platformLabel}</Text>
              ) : null}
            </View>
          </View>
          <View style={styles.shopRight}>
            <Text style={[styles.shopLink, item.url ? styles.shopLinkActive : null]}>
              进店
            </Text>
            <Ionicons name="chevron-forward" size={16} color={colors.textMuted} />
          </View>
        </Pressable>

        {/* 价格走势 */}
        <DetailSection title="价格走势">
          {trend ? (
            <>
              <View style={styles.trendStats}>
                <TrendStat label="当前价" value={`¥${trend.currentPrice}`} primary />
                <TrendStat label="30天最低" value={`¥${trend.lowestPrice}`} success />
                <TrendStat
                  label="最低价距今"
                  value={`${trend.lowestPriceDaysAgo}天`}
                />
              </View>
              <PriceTrendChart points={trend.points} />
              <PriceAlertRow
                enabled={alertEnabled}
                targetPrice={displayTargetPrice}
                loading={alertLoading}
                onPress={openPriceAlertFlow}
                variant="inline"
              />
            </>
          ) : (
            <Text style={styles.emptyTrend}>
              {loading ? '加载中…' : '暂无价格走势数据'}
            </Text>
          )}
        </DetailSection>

        {/* 购买方案 */}
        {purchaseDecision && (
          <DetailSection title="购买方案">
            <PurchaseStepsFlow
              decision={purchaseDecision}
              currentPlatformKey={
                item.platformKey ?? platformKeyFromLabel(item.platform)
              }
              shopLabel={shopLabel}
              listPrice={
                bestOfferSummary?.comparison?.find(
                  (c) =>
                    c.platform ===
                    (item.platformKey ?? platformKeyFromLabel(item.platform)),
                )?.theoretical_price ?? item.price
              }
              finalPrice={
                bestOfferSummary?.comparison?.find(
                  (c) =>
                    c.platform ===
                    (item.platformKey ?? platformKeyFromLabel(item.platform)),
                )?.final_price ?? item.price
              }
              embedded
            />
          </DetailSection>
        )}
      </ScrollView>
      <PriceAlertConfirmSheet
        visible={sheetVisible}
        item={item}
        targetPrice={targetPrice}
        currentPrice={currentRef}
        lowestPrice={lowestRef}
        defaultScope={followContext.defaultScope}
        loading={alertLoading}
        forecastHint={forecastHint}
        onClose={() => setSheetVisible(false)}
        onConfirm={handleConfirmAlert}
        onMoreSettings={handleMoreSettings}
      />
      <LoadingOverlay visible={loading} message="加载商品信息…" />
    </SafeAreaView>
  );
}

function MetricItem({
  label,
  value,
  highlight,
}: {
  label: string;
  value: string;
  highlight?: boolean;
}) {
  const styles = useThemedStyles(createStyles);
  return (
    <View style={styles.metricItem}>
      <Text style={styles.metricLabel}>{label}</Text>
      <Text style={[styles.metricValue, highlight && styles.metricHighlight]}>
        {value}
      </Text>
    </View>
  );
}

function TrendStat({
  label,
  value,
  primary,
  success,
}: {
  label: string;
  value: string;
  primary?: boolean;
  success?: boolean;
}) {
  const styles = useThemedStyles(createStyles);
  return (
    <View style={styles.trendStat}>
      <Text style={styles.trendStatLabel}>{label}</Text>
      <Text
        style={[
          styles.trendStatValue,
          primary && styles.trendStatPrimary,
          success && styles.trendStatSuccess,
        ]}
      >
        {value}
      </Text>
    </View>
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
    flex: 1,
  },
  scrollContent: {
    paddingBottom: spacing.xxl,
  },
  mainCard: {
    backgroundColor: colors.surface,
    paddingHorizontal: spacing.md,
    paddingTop: spacing.md,
    paddingBottom: spacing.md,
    marginBottom: spacing.sm,
  },
  priceBlock: {
    marginBottom: spacing.sm,
  },
  priceMainRow: {
    flexDirection: 'row',
    alignItems: 'flex-end',
    flexWrap: 'wrap',
    gap: spacing.sm,
  },
  priceSymbol: {
    fontSize: 18,
    fontWeight: '700',
    color: colors.error,
    marginBottom: 4,
  },
  price: {
    fontSize: 32,
    fontWeight: '800',
    color: colors.error,
    lineHeight: 36,
  },
  promoTag: {
    backgroundColor: 'rgba(239, 68, 68, 0.15)',
    paddingHorizontal: spacing.sm,
    paddingVertical: 4,
    borderRadius: radius.sm,
    marginBottom: 6,
  },
  promoTagText: {
    fontSize: typography.small,
    color: colors.error,
    fontWeight: '600',
  },
  original: {
    fontSize: typography.caption,
    color: colors.textMuted,
    textDecorationLine: 'line-through',
    marginTop: 4,
  },
  title: {
    fontSize: typography.body,
    fontWeight: '600',
    color: colors.text,
    lineHeight: 22,
    marginBottom: spacing.xs,
  },
  subtitle: {
    fontSize: typography.caption,
    color: colors.textSecondary,
    lineHeight: 20,
    marginBottom: spacing.sm,
  },
  categoryLine: {
    fontSize: typography.small,
    color: colors.textMuted,
    marginBottom: spacing.xs,
  },
  brandLine: {
    fontSize: typography.small,
    color: colors.textSecondary,
    marginBottom: spacing.sm,
  },
  tagScroll: {
    gap: spacing.sm,
    paddingBottom: spacing.sm,
  },
  tag: {
    backgroundColor: colors.background,
    paddingHorizontal: spacing.sm,
    paddingVertical: 4,
    borderRadius: radius.sm,
    borderWidth: StyleSheet.hairlineWidth,
    borderColor: colors.border,
  },
  tagText: {
    fontSize: typography.small,
    color: colors.textSecondary,
  },
  metricsRow: {
    flexDirection: 'row',
    alignItems: 'center',
    paddingTop: spacing.sm,
    borderTopWidth: StyleSheet.hairlineWidth,
    borderTopColor: colors.border,
  },
  metricItem: {
    flex: 1,
    alignItems: 'center',
  },
  metricLabel: {
    fontSize: typography.small,
    color: colors.textMuted,
    marginBottom: 2,
  },
  metricValue: {
    fontSize: typography.caption,
    fontWeight: '700',
    color: colors.text,
  },
  metricHighlight: {
    color: colors.success,
  },
  metricDivider: {
    width: StyleSheet.hairlineWidth,
    height: 28,
    backgroundColor: colors.border,
  },
  shopCard: {
    flexDirection: 'row',
    alignItems: 'center',
    justifyContent: 'space-between',
    backgroundColor: colors.surface,
    paddingHorizontal: spacing.md,
    paddingVertical: spacing.md,
    marginBottom: spacing.sm,
  },
  shopLeft: {
    flexDirection: 'row',
    alignItems: 'center',
    flex: 1,
    gap: spacing.md,
  },
  shopIcon: {
    width: 40,
    height: 40,
    borderRadius: radius.md,
    backgroundColor: colors.background,
    alignItems: 'center',
    justifyContent: 'center',
  },
  shopInfo: {
    flex: 1,
  },
  shopName: {
    fontSize: typography.body,
    fontWeight: '700',
    color: colors.text,
  },
  shopSub: {
    fontSize: typography.small,
    color: colors.textMuted,
    marginTop: 2,
  },
  shopRight: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: 2,
  },
  shopLink: {
    fontSize: typography.caption,
    color: colors.textMuted,
  },
  shopLinkActive: {
    color: colors.primary,
    fontWeight: '600',
  },
  pressed: {
    opacity: 0.85,
  },
  section: {
    backgroundColor: colors.surface,
    marginBottom: spacing.sm,
    paddingBottom: spacing.md,
  },
  sectionHead: {
    paddingHorizontal: spacing.md,
    paddingTop: spacing.md,
    marginBottom: spacing.sm,
  },
  sectionBody: {
    paddingHorizontal: spacing.md,
  },
  trendStats: {
    flexDirection: 'row',
    marginBottom: spacing.md,
    gap: spacing.md,
  },
  trendStat: {
    flex: 1,
    backgroundColor: colors.background,
    borderRadius: radius.sm,
    paddingVertical: spacing.sm,
    paddingHorizontal: spacing.sm,
    alignItems: 'center',
  },
  trendStatLabel: {
    fontSize: typography.small,
    color: colors.textMuted,
    marginBottom: 4,
  },
  trendStatValue: {
    fontSize: typography.caption,
    fontWeight: '700',
    color: colors.text,
  },
  trendStatPrimary: {
    color: colors.primary,
  },
  trendStatSuccess: {
    color: colors.success,
  },
  emptyTrend: {
    fontSize: typography.caption,
    color: colors.textMuted,
    paddingVertical: spacing.lg,
    textAlign: 'center',
  },
  });
}
