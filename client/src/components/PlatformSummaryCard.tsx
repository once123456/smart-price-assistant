import { Ionicons } from '@expo/vector-icons';
import {
  Dimensions,
  StyleSheet,
  Text,
  View,
} from 'react-native';
import type { AppTheme } from '../contexts/ThemeContext';
import { useTheme } from '../contexts/ThemeContext';
import { getPlatformTheme } from '../constants/platforms';
import { radius, spacing, typography } from '../constants/theme';
import { useThemedStyles } from '../hooks/useThemedStyles';
import type { PlatformSummary } from '../types/platformSummary';

const CARD_WIDTH = Dimensions.get('window').width - spacing.lg * 2;

interface PlatformSummaryCardProps {
  summary: PlatformSummary;
}

export function PlatformSummaryCard({ summary }: PlatformSummaryCardProps) {
  const { colors } = useTheme();
  const styles = useThemedStyles(createStyles);
  const theme = getPlatformTheme(summary.platformKey, colors.primary);

  return (
    <View style={[styles.card, { width: CARD_WIDTH, borderColor: theme.accent }]}>
      <View style={[styles.headerBar, { backgroundColor: theme.muted }]}>
        <View style={styles.headerLeft}>
          <Ionicons name={theme.icon as keyof typeof Ionicons.glyphMap} size={22} color={theme.accent} />
          <Text style={[styles.platformName, { color: theme.accent }]}>
            {summary.platformLabel}
          </Text>
        </View>
        <View style={[styles.rankBadge, { backgroundColor: theme.accent }]}>
          <Text style={styles.rankText}>#{summary.rank}</Text>
        </View>
      </View>

      <Text style={styles.recommendReason}>{summary.recommendReason}</Text>

      <View style={styles.section}>
        <Text style={styles.sectionTitle}>召回能力</Text>
        <View style={styles.metricsRow}>
          <Metric label="相关商品" value={`${summary.recallCount} 件`} styles={styles} />
          <Metric
            label="高置信匹配"
            value={`${summary.highConfidenceCount} 件`}
            styles={styles}
          />
        </View>
      </View>

      <View style={styles.section}>
        <Text style={styles.sectionTitle}>价格力</Text>
        <View style={styles.metricsRow}>
          <Metric label="最低价" value={`¥${summary.minPrice}`} highlight styles={styles} />
          <Metric label="均价" value={`¥${summary.avgPrice}`} styles={styles} />
          <Metric label="价格带" value={summary.priceBand} styles={styles} />
        </View>
      </View>

      <View style={styles.section}>
        <Text style={styles.sectionTitle}>折扣力</Text>
        <View style={styles.metricsRow}>
          <Metric
            label="预计可省"
            value={`¥${summary.maxSavings}`}
            highlight
            styles={styles}
          />
          <Metric
            label="优惠"
            value={summary.discountTags.length ? summary.discountTags.join(' · ') : '暂无'}
            styles={styles}
          />
        </View>
      </View>

      {summary.tags.length > 0 && (
        <View style={styles.tagRow}>
          {summary.tags.map((tag) => (
            <View
              key={tag}
              style={[styles.tag, { backgroundColor: theme.muted, borderColor: theme.accent }]}
            >
              <Text style={[styles.tagText, { color: theme.accent }]}>{tag}</Text>
            </View>
          ))}
        </View>
      )}
    </View>
  );
}

function Metric({
  label,
  value,
  highlight,
  styles,
}: {
  label: string;
  value: string;
  highlight?: boolean;
  styles: ReturnType<typeof createStyles>;
}) {
  const { colors } = useTheme();
  return (
    <View style={styles.metric}>
      <Text style={styles.metricLabel}>{label}</Text>
      <Text style={[styles.metricValue, highlight && { color: colors.price }]}>
        {value}
      </Text>
    </View>
  );
}

function createStyles(theme: AppTheme) {
  const { colors } = theme;
  return StyleSheet.create({
    card: {
      backgroundColor: colors.surface,
      borderRadius: radius.lg,
      borderWidth: 1.5,
      padding: spacing.md,
      marginHorizontal: spacing.lg,
    },
    headerBar: {
      flexDirection: 'row',
      alignItems: 'center',
      justifyContent: 'space-between',
      borderRadius: radius.md,
      padding: spacing.sm,
      marginBottom: spacing.md,
    },
    headerLeft: {
      flexDirection: 'row',
      alignItems: 'center',
      gap: spacing.sm,
    },
    platformName: {
      fontSize: typography.title,
      fontWeight: '700',
    },
    rankBadge: {
      paddingHorizontal: spacing.sm,
      paddingVertical: spacing.xs,
      borderRadius: radius.full,
    },
    rankText: {
      color: '#fff',
      fontSize: typography.small,
      fontWeight: '700',
    },
    recommendReason: {
      fontSize: typography.body,
      color: colors.text,
      lineHeight: 22,
      marginBottom: spacing.md,
    },
    section: {
      marginBottom: spacing.md,
    },
    sectionTitle: {
      fontSize: typography.small,
      fontWeight: '700',
      color: colors.textMuted,
      marginBottom: spacing.xs,
      textTransform: 'uppercase',
      letterSpacing: 0.4,
    },
    metricsRow: {
      flexDirection: 'row',
      flexWrap: 'wrap',
      gap: spacing.md,
    },
    metric: {
      minWidth: '28%',
    },
    metricLabel: {
      fontSize: typography.small,
      color: colors.textMuted,
      marginBottom: 2,
    },
    metricValue: {
      fontSize: typography.body,
      fontWeight: '600',
      color: colors.text,
    },
    tagRow: {
      flexDirection: 'row',
      flexWrap: 'wrap',
      gap: spacing.xs,
    },
    tag: {
      paddingHorizontal: spacing.sm,
      paddingVertical: spacing.xs,
      borderRadius: radius.full,
      borderWidth: 1,
    },
    tagText: {
      fontSize: typography.small,
      fontWeight: '600',
    },
  });
}

export { CARD_WIDTH };
