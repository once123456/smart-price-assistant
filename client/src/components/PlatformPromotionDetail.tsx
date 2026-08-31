import { useCallback, useState } from 'react';
import { patchPlatformPromotionPreference } from '../services/platformPromotionPreference';
import {
  ActivityIndicator,
  ScrollView,
  StyleSheet,
  Switch,
  Text,
  View,
} from 'react-native';
import type { AppTheme } from '../contexts/ThemeContext';
import { radius, spacing, typography } from '../constants/theme';
import { useThemedStyles } from '../hooks/useThemedStyles';
import type {
  BestOfferSummary,
  PlatformOffer,
  PlatformSummary,
  PromotionOption,
} from '../types/platformSummary';

interface PlatformDiscountSectionProps {
  platform: PlatformSummary;
  platformOffer?: PlatformOffer | null;
  bestOfferSummary?: BestOfferSummary | null;
  taskId?: string;
  theme: { accent: string; muted: string };
  metricStyles: {
    metricsRow: object;
    metric: object;
    metricLabel: object;
    metricValue: object;
    section: object;
    sectionTitle: object;
  };
  priceHighlightColor: string;
  onPromotionPreferenceChange?: () => void | Promise<void>;
}

function formatMoney(value: number): string {
  return value.toFixed(2);
}

function DiscountMetric({
  label,
  value,
  highlight,
  styles,
  highlightColor,
}: {
  label: string;
  value: string;
  highlight?: boolean;
  styles: PlatformDiscountSectionProps['metricStyles'];
  highlightColor: string;
}) {
  return (
    <View style={styles.metric}>
      <Text style={styles.metricLabel}>{label}</Text>
      <Text
        style={[styles.metricValue, highlight && { color: highlightColor }]}
        numberOfLines={1}
      >
        {value}
      </Text>
    </View>
  );
}

function promotionStatusLabel(promo: PromotionOption): string | null {
  if (promo.opted_out) return '已取消';
  if (promo.effective_status !== 'active') {
    if (promo.effective_status === 'expired') return '已过期';
    if (promo.effective_status === 'upcoming') return '未开始';
    return '不可用';
  }
  if (promo.blocked_reason?.includes('已使用')) return '已使用';
  if (promo.is_claim_required && !promo.claimed) return '需领券';
  if (promo.blocked_reason?.includes('未满')) return '未满门槛';
  if (!promo.usable && promo.blocked_reason) return '不可用';
  return null;
}

function canTogglePromotion(promo: PromotionOption): boolean {
  if (promo.effective_status !== 'active') return false;
  if (promo.blocked_reason?.includes('已使用')) return false;
  return true;
}

function PromotionRow({
  promo,
  theme,
  styles,
  toggling,
  onToggle,
}: {
  promo: PromotionOption;
  theme: { accent: string; muted: string };
  styles: ReturnType<typeof createStyles>;
  toggling: boolean;
  onToggle: (promo: PromotionOption, enabled: boolean) => void;
}) {
  const status = promotionStatusLabel(promo);
  const toggleable = canTogglePromotion(promo);
  const enabled = !promo.opted_out;

  return (
    <View
      style={[
        styles.promoRow,
        { backgroundColor: theme.muted, borderColor: `${theme.accent}33` },
      ]}
    >
      <View style={styles.promoMain}>
        <Text style={styles.promoTitle} numberOfLines={2}>
          {promo.title}
        </Text>
        <View style={styles.promoMeta}>
          <Text style={[styles.promoAmount, { color: theme.accent }]}>
            ¥{formatMoney(promo.discount_amount)}
          </Text>
          {status ? (
            <Text style={styles.promoStatus}>{status}</Text>
          ) : null}
        </View>
        {!promo.usable && promo.blocked_reason && !promo.opted_out ? (
          <Text style={styles.promoReason} numberOfLines={2}>
            {promo.blocked_reason}
          </Text>
        ) : null}
      </View>
      {toggling ? (
        <ActivityIndicator size="small" color={theme.accent} />
      ) : (
        <Switch
          value={enabled}
          onValueChange={(next) => onToggle(promo, next)}
          disabled={!toggleable}
          trackColor={{ false: '#ccc', true: `${theme.accent}88` }}
          thumbColor={enabled ? theme.accent : '#f4f3f4'}
        />
      )}
    </View>
  );
}

export function PlatformDiscountSection({
  platform,
  platformOffer,
  bestOfferSummary,
  taskId,
  theme,
  metricStyles,
  priceHighlightColor,
  onPromotionPreferenceChange,
}: PlatformDiscountSectionProps) {
  const styles = useThemedStyles(createStyles);
  const [togglingKey, setTogglingKey] = useState<string | null>(null);

  const comparison = bestOfferSummary?.comparison?.find(
    (row) => row.platform === platform.platformKey,
  );
  const reachablePrice =
    platformOffer?.final_reachable_price ??
    comparison?.final_price ??
    platform.minPrice;
  const savings = platform.maxSavings;
  const promotions = platformOffer?.promotions ?? [];
  const fallbackTags = platform.discountTags;

  const handleToggle = useCallback(
    async (promo: PromotionOption, enabled: boolean) => {
      if (!taskId || !onPromotionPreferenceChange) return;
      setTogglingKey(promo.promotion_key);
      try {
        await patchPlatformPromotionPreference({
          taskId,
          platformKey: platform.platformKey,
          promotionModel: promo.promotion_model,
          promotionId: promo.promotion_id,
          optedOut: !enabled,
        });
        await onPromotionPreferenceChange();
      } finally {
        setTogglingKey(null);
      }
    },
    [taskId, onPromotionPreferenceChange, platform.platformKey],
  );

  return (
    <View style={metricStyles.section}>
      <Text style={metricStyles.sectionTitle}>折扣力</Text>

      <View style={metricStyles.metricsRow}>
        <DiscountMetric
          label="预计可省"
          value={`¥${formatMoney(savings)}`}
          highlight={savings > 0}
          styles={metricStyles}
          highlightColor={priceHighlightColor}
        />
        <DiscountMetric
          label="可达价"
          value={`¥${formatMoney(reachablePrice)}`}
          highlight
          styles={metricStyles}
          highlightColor={priceHighlightColor}
        />
        {comparison &&
        comparison.theoretical_price < reachablePrice - 0.01 ? (
          <DiscountMetric
            label="理论价"
            value={`¥${formatMoney(comparison.theoretical_price)}`}
            styles={metricStyles}
            highlightColor={priceHighlightColor}
          />
        ) : null}
      </View>

      {promotions.length > 0 ? (
        <ScrollView
          style={styles.promoList}
          nestedScrollEnabled
          showsVerticalScrollIndicator={false}
        >
          {promotions.map((promo) => (
            <PromotionRow
              key={promo.promotion_key}
              promo={promo}
              theme={theme}
              styles={styles}
              toggling={togglingKey === promo.promotion_key}
              onToggle={handleToggle}
            />
          ))}
        </ScrollView>
      ) : (
        <View style={styles.couponRow}>
          {fallbackTags.length > 0 ? (
            fallbackTags.map((tag) => (
              <View
                key={tag}
                style={[
                  styles.couponChip,
                  { backgroundColor: theme.muted, borderColor: `${theme.accent}66` },
                ]}
              >
                <Text
                  style={[styles.couponChipText, { color: theme.accent }]}
                  numberOfLines={1}
                >
                  {tag}
                </Text>
              </View>
            ))
          ) : (
            <Text style={styles.couponEmpty}>暂无可用优惠券</Text>
          )}
        </View>
      )}

      {comparison && !comparison.reachable && comparison.reason ? (
        <Text style={styles.couponHint}>{comparison.reason}</Text>
      ) : null}
    </View>
  );
}

function createStyles(theme: AppTheme) {
  const { colors } = theme;
  return StyleSheet.create({
    couponRow: {
      flexDirection: 'row',
      flexWrap: 'wrap',
      gap: spacing.xs,
      marginTop: spacing.sm,
    },
    couponChip: {
      paddingHorizontal: spacing.sm,
      paddingVertical: 4,
      borderRadius: radius.full,
      borderWidth: 1,
      maxWidth: '100%',
    },
    couponChipText: {
      fontSize: typography.small,
      fontWeight: '600',
    },
    couponEmpty: {
      fontSize: typography.caption,
      color: colors.textMuted,
    },
    couponHint: {
      marginTop: spacing.xs,
      fontSize: typography.small,
      color: colors.textMuted,
      lineHeight: 18,
    },
    promoList: {
      marginTop: spacing.sm,
      maxHeight: 160,
    },
    promoRow: {
      flexDirection: 'row',
      alignItems: 'center',
      gap: spacing.sm,
      paddingHorizontal: spacing.sm,
      paddingVertical: spacing.xs,
      borderRadius: radius.md,
      borderWidth: 1,
      marginBottom: spacing.xs,
    },
    promoMain: {
      flex: 1,
      minWidth: 0,
    },
    promoTitle: {
      fontSize: typography.small,
      color: colors.text,
      fontWeight: '500',
    },
    promoMeta: {
      flexDirection: 'row',
      alignItems: 'center',
      gap: spacing.xs,
      marginTop: 2,
    },
    promoAmount: {
      fontSize: typography.small,
      fontWeight: '700',
    },
    promoStatus: {
      fontSize: typography.caption,
      color: colors.textMuted,
    },
    promoReason: {
      marginTop: 2,
      fontSize: typography.caption,
      color: colors.textMuted,
      lineHeight: 16,
    },
  });
}
