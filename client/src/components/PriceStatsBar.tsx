import { Ionicons } from '@expo/vector-icons';
import { ActivityIndicator, StyleSheet, Text, View } from 'react-native';
import type { AppTheme } from '../contexts/ThemeContext';
import { useTheme } from '../contexts/ThemeContext';
import { spacing, typography } from '../constants/theme';
import { useThemedStyles } from '../hooks/useThemedStyles';
import type { ProductListStats } from '../types/product';

interface PriceStatsBarProps {
  stats: ProductListStats;
  /** 平台内列表时为 true，最低价文案改为「平台最低」 */
  scopedToPlatform?: boolean;
}

export function PriceStatsBar({ stats, scopedToPlatform }: PriceStatsBarProps) {
  const { colors } = useTheme();
  const styles = useThemedStyles(createStyles);
  const isLoading = stats.summaryStatus === 'loading';
  const isUnavailable = stats.summaryStatus === 'unavailable';
  const summary = stats.summary ?? buildFallbackSummary(stats);
  const savingsPct =
    stats.avgPrice > 0
      ? Math.round(((stats.avgPrice - stats.minPrice) / stats.avgPrice) * 100)
      : 0;

  return (
    <View style={styles.banner}>
      <View style={styles.bannerHeader}>
        <Ionicons name="sparkles" size={16} color={colors.primary} />
        <Text style={styles.bannerTitle}>比价洞察</Text>
        <View style={styles.aiPill}>
          <Text style={styles.aiPillText}>AI</Text>
        </View>
      </View>

      {isLoading ? (
        <View style={styles.loadingRow}>
          <ActivityIndicator size="small" color={colors.primary} />
          <Text style={styles.loadingText}>正在生成分析…</Text>
        </View>
      ) : isUnavailable ? (
        <Text style={styles.summaryMuted}>暂无法生成 AI 总结</Text>
      ) : (
        <Text style={styles.summary} numberOfLines={3}>
          {summary}
        </Text>
      )}

      <View style={styles.metricsRow}>
        <MetricInline
          label={scopedToPlatform ? '平台最低' : '全网最低'}
          value={`¥${stats.minPrice}`}
          highlight
          styles={styles}
        />
        <View style={styles.metricDivider} />
        <MetricInline label="均价" value={`¥${stats.avgPrice}`} styles={styles} />
        {stats.lowestPlatform ? (
          <>
            <View style={styles.metricDivider} />
            <MetricInline label="最低平台" value={stats.lowestPlatform} styles={styles} />
          </>
        ) : null}
        {savingsPct > 0 ? (
          <>
            <View style={styles.metricDivider} />
            <MetricInline label="较均价" value={`-${savingsPct}%`} accent styles={styles} />
          </>
        ) : null}
      </View>
    </View>
  );
}

function MetricInline({
  label,
  value,
  highlight,
  accent,
  styles,
}: {
  label: string;
  value: string;
  highlight?: boolean;
  accent?: boolean;
  styles: ReturnType<typeof createStyles>;
}) {
  return (
    <View style={styles.metric}>
      <Text style={styles.metricLabel}>{label}</Text>
      <Text
        style={[
          styles.metricValue,
          highlight && styles.metricHighlight,
          accent && styles.metricAccent,
        ]}
      >
        {value}
      </Text>
    </View>
  );
}

function buildFallbackSummary(stats: ProductListStats): string {
  const parts: string[] = [
    `全网最低 ¥${stats.minPrice}，平台均价 ¥${stats.avgPrice}。`,
  ];
  if (stats.lowestPlatform) {
    parts.push(`当前最低价在 ${stats.lowestPlatform}。`);
  }
  return parts.join('');
}

function createStyles(theme: AppTheme) {
  const { colors } = theme;
  return StyleSheet.create({
    banner: {
      backgroundColor: colors.primaryMuted,
      borderBottomWidth: StyleSheet.hairlineWidth,
      borderBottomColor: colors.border,
      paddingHorizontal: spacing.md,
      paddingVertical: spacing.sm,
    },
    bannerHeader: {
      flexDirection: 'row',
      alignItems: 'center',
      gap: spacing.xs,
      marginBottom: 4,
    },
    bannerTitle: {
      fontSize: typography.small,
      fontWeight: '700',
      color: colors.text,
      flex: 1,
    },
    aiPill: {
      backgroundColor: colors.primary,
      paddingHorizontal: 6,
      paddingVertical: 2,
      borderRadius: 3,
    },
    aiPillText: {
      fontSize: 10,
      fontWeight: '800',
      color: colors.text,
    },
    summary: {
      fontSize: typography.caption,
      lineHeight: 18,
      color: colors.textSecondary,
      marginBottom: spacing.sm,
    },
    summaryMuted: {
      fontSize: typography.caption,
      color: colors.textMuted,
      marginBottom: spacing.sm,
    },
    loadingRow: {
      flexDirection: 'row',
      alignItems: 'center',
      gap: spacing.sm,
      marginBottom: spacing.sm,
    },
    loadingText: {
      fontSize: typography.caption,
      color: colors.textMuted,
    },
    metricsRow: {
      flexDirection: 'row',
      alignItems: 'center',
      flexWrap: 'wrap',
    },
    metric: {
      paddingRight: spacing.sm,
    },
    metricDivider: {
      width: 1,
      height: 28,
      backgroundColor: colors.border,
      marginRight: spacing.sm,
    },
    metricLabel: {
      fontSize: 10,
      color: colors.textMuted,
    },
    metricValue: {
      fontSize: typography.caption,
      fontWeight: '700',
      color: colors.text,
      marginTop: 1,
    },
    metricHighlight: {
      fontSize: typography.body,
      color: colors.success,
    },
    metricAccent: {
      color: colors.success,
    },
  });
}
