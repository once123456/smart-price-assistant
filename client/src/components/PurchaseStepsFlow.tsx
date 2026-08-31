import { Ionicons } from '@expo/vector-icons';
import { StyleSheet, Text, View } from 'react-native';
import type { AppTheme } from '../contexts/ThemeContext';
import { useTheme } from '../contexts/ThemeContext';
import { radius, spacing, typography } from '../constants/theme';
import { useThemedStyles } from '../hooks/useThemedStyles';
import type { PurchaseDecision } from '../types/purchasePlan';
import { getPlatformTheme, PLATFORM_KEY_TO_LABEL } from '../constants/platforms';
import { cleanAiTextLine, coerceAiTextLines } from '../utils/aiTextLines';

interface PurchaseStepsFlowProps {
  decision: PurchaseDecision;
  currentPlatformKey: string;
  shopLabel?: string | null;
  listPrice?: number;
  finalPrice?: number;
  embedded?: boolean;
}

export function PurchaseStepsFlow({
  decision,
  currentPlatformKey,
  shopLabel,
  listPrice,
  finalPrice,
  embedded = false,
}: PurchaseStepsFlowProps) {
  const { colors } = useTheme();
  const styles = useThemedStyles(createStyles);
  const platformTheme = getPlatformTheme(currentPlatformKey, colors.primary);
  const platformLabel = PLATFORM_KEY_TO_LABEL[currentPlatformKey] ?? currentPlatformKey;

  const sortedSteps = [...(decision.steps ?? [])].sort((a, b) => a.order - b.order);
  const whyLines = coerceAiTextLines(decision.why, 5);
  const summaryText = cleanAiTextLine(decision.summary);
  const showPriceLine =
    listPrice != null &&
    finalPrice != null &&
    Math.abs(listPrice - finalPrice) > 0.01;

  return (
    <View style={[styles.wrap, embedded && styles.wrapEmbedded]}>
      <View style={styles.header}>
        <View style={[styles.platformBadge, { backgroundColor: platformTheme.muted }]}>
          <Text style={[styles.platformBadgeText, { color: platformTheme.accent }]}>
            {platformLabel}
          </Text>
        </View>
        {shopLabel ? (
          <Text style={styles.shopLabel}>{shopLabel}</Text>
        ) : null}
        <Text style={styles.summary}>{summaryText}</Text>
        {showPriceLine && (
          <Text style={styles.priceLine}>
            标价 ¥{listPrice} → 预计到手 ¥{finalPrice}
          </Text>
        )}
      </View>

      {whyLines.length > 0 && (
        <View style={styles.whyBlock}>
          {whyLines.map((line, idx) => (
            <View key={`${idx}-${line}`} style={styles.whyRow}>
              <Ionicons name="checkmark-circle" size={16} color={colors.success} />
              <Text style={styles.whyText}>{line}</Text>
            </View>
          ))}
        </View>
      )}

      <View style={styles.flow}>
        {sortedSteps.map((step, index) => (
          <View key={`${step.order}-${step.title}`} style={styles.stepRow}>
            <View style={styles.stepRail}>
              <View style={[styles.stepDot, index === 0 && styles.stepDotActive]}>
                <Text style={[styles.stepNum, index === 0 && styles.stepNumActive]}>
                  {step.order}
                </Text>
              </View>
              {index < sortedSteps.length - 1 && <View style={styles.stepLine} />}
            </View>
            <View style={styles.stepBody}>
              <Text style={styles.stepTitle}>{step.title}</Text>
              <Text style={styles.stepDetail}>{step.detail}</Text>
            </View>
          </View>
        ))}
      </View>

      {(decision.warnings ?? []).length > 0 && (
        <View style={styles.warnBlock}>
          {decision.warnings!.map((w) => (
            <View key={w} style={styles.warnRow}>
              <Ionicons name="warning-outline" size={16} color={colors.primary} />
              <Text style={styles.warnText}>{w}</Text>
            </View>
          ))}
        </View>
      )}
    </View>
  );
}

function createStyles(theme: AppTheme) {
  const { colors } = theme;
  return StyleSheet.create({
    wrap: {
      marginBottom: spacing.lg,
    },
    wrapEmbedded: {
      marginBottom: 0,
    },
    header: {
      marginBottom: spacing.md,
      gap: spacing.xs,
    },
    shopLabel: {
      fontSize: typography.caption,
      color: colors.textMuted,
    },
    summary: {
      fontSize: typography.body,
      fontWeight: '700',
      color: colors.text,
      lineHeight: 22,
    },
    priceLine: {
      fontSize: typography.body,
      fontWeight: '600',
      color: colors.success,
    },
    platformBadge: {
      alignSelf: 'flex-start',
      paddingHorizontal: spacing.sm,
      paddingVertical: 4,
      borderRadius: radius.full,
    },
    platformBadgeText: {
      fontSize: typography.small,
      fontWeight: '600',
    },
    whyBlock: {
      marginBottom: spacing.md,
      gap: spacing.xs,
    },
    whyRow: {
      flexDirection: 'row',
      alignItems: 'flex-start',
      gap: spacing.sm,
    },
    whyText: {
      flex: 1,
      fontSize: typography.caption,
      color: colors.textMuted,
      lineHeight: 18,
    },
    flow: {
      gap: 0,
    },
    stepRow: {
      flexDirection: 'row',
      gap: spacing.md,
    },
    stepRail: {
      alignItems: 'center',
      width: 28,
    },
    stepDot: {
      width: 28,
      height: 28,
      borderRadius: 14,
      borderWidth: 2,
      borderColor: colors.border,
      backgroundColor: colors.surface,
      alignItems: 'center',
      justifyContent: 'center',
    },
    stepDotActive: {
      borderColor: colors.primary,
      backgroundColor: colors.primarySoft,
    },
    stepNum: {
      fontSize: typography.small,
      fontWeight: '700',
      color: colors.textMuted,
    },
    stepNumActive: {
      color: colors.primary,
    },
    stepLine: {
      flex: 1,
      width: 2,
      minHeight: 24,
      backgroundColor: colors.border,
      marginVertical: 4,
    },
    stepBody: {
      flex: 1,
      paddingBottom: spacing.md,
    },
    stepTitle: {
      fontSize: typography.body,
      fontWeight: '600',
      color: colors.text,
      marginBottom: spacing.xs,
    },
    stepDetail: {
      fontSize: typography.caption,
      color: colors.textMuted,
      lineHeight: 18,
    },
    warnBlock: {
      marginTop: spacing.sm,
      padding: spacing.md,
      borderRadius: radius.md,
      backgroundColor: colors.primarySoft,
      gap: spacing.xs,
    },
    warnRow: {
      flexDirection: 'row',
      alignItems: 'flex-start',
      gap: spacing.sm,
    },
    warnText: {
      flex: 1,
      fontSize: typography.caption,
      color: colors.textMuted,
      lineHeight: 18,
    },
  });
}
