import { Ionicons } from '@expo/vector-icons';
import { memo, useEffect, useRef } from 'react';
import { Animated, StyleSheet, Text, View } from 'react-native';
import type { AppTheme } from '../contexts/ThemeContext';
import { useTheme } from '../contexts/ThemeContext';
import type { StagedProgressStage } from '../hooks/useStagedProgress';
import { radius, spacing, typography } from '../constants/theme';
import { useThemedStyles } from '../hooks/useThemedStyles';

export interface StagedLoadingViewProps {
  stages: readonly StagedProgressStage[];
  activeIndex: number;
  completedCount: number;
  title?: string;
  subtitle?: string;
  hint?: string;
  waitingOnLastStage?: boolean;
}

function StageRow({
  stage,
  index,
  activeIndex,
  completedCount,
}: {
  stage: StagedProgressStage;
  index: number;
  activeIndex: number;
  completedCount: number;
}) {
  const { colors } = useTheme();
  const styles = useThemedStyles(createStyles);
  const pulse = useRef(new Animated.Value(0.45)).current;

  const isDone = index < completedCount;
  const isActive = index === activeIndex && !isDone;

  useEffect(() => {
    if (!isActive) {
      pulse.setValue(0.45);
      return undefined;
    }
    const loop = Animated.loop(
      Animated.sequence([
        Animated.timing(pulse, { toValue: 1, duration: 600, useNativeDriver: true }),
        Animated.timing(pulse, { toValue: 0.45, duration: 600, useNativeDriver: true }),
      ]),
    );
    loop.start();
    return () => loop.stop();
  }, [isActive, pulse]);

  return (
    <View style={styles.stepRow}>
      {isDone ? (
        <Ionicons name="checkmark-circle" size={20} color={colors.success} />
      ) : isActive ? (
        <Animated.View style={[styles.activeDot, { opacity: pulse }]} />
      ) : (
        <View style={styles.pendingDot} />
      )}
      <Text
        style={[
          styles.stepLabel,
          isDone && styles.stepLabelDone,
          isActive && styles.stepLabelActive,
          !isDone && !isActive && styles.stepLabelPending,
        ]}
      >
        {stage.label}
      </Text>
    </View>
  );
}

const StageRowMemo = memo(StageRow);

export function StagedLoadingView({
  stages,
  activeIndex,
  completedCount,
  title = '正在为你比价各平台',
  subtitle,
  hint,
  waitingOnLastStage = false,
}: StagedLoadingViewProps) {
  const styles = useThemedStyles(createStyles);
  const progress = useRef(new Animated.Value(0)).current;
  const stageCount = stages.length;
  const displayStep = Math.min(activeIndex + 1, stageCount);
  const progressRatio =
    stageCount > 0 ? Math.min(1, (completedCount + (waitingOnLastStage ? 0.15 : 0.35)) / stageCount) : 0;

  useEffect(() => {
    Animated.timing(progress, {
      toValue: progressRatio,
      duration: 320,
      useNativeDriver: false,
    }).start();
  }, [progress, progressRatio]);

  const barWidth = progress.interpolate({
    inputRange: [0, 1],
    outputRange: ['0%', '100%'],
  });

  return (
    <View style={styles.wrap}>
      <View style={styles.card}>
        <Text style={styles.title}>{title}</Text>
        {subtitle ? <Text style={styles.subtitle}>{subtitle}</Text> : null}

        <View style={styles.progressTrack}>
          <Animated.View style={[styles.progressFill, { width: barWidth }]} />
        </View>
        <Text style={styles.stepCounter}>
          步骤 {displayStep}/{stageCount}
        </Text>

        <View style={styles.steps}>
          {stages.map((stage, index) => (
            <StageRowMemo
              key={stage.key}
              stage={stage}
              index={index}
              activeIndex={activeIndex}
              completedCount={completedCount}
            />
          ))}
        </View>

        {hint ? <Text style={styles.hint}>{hint}</Text> : null}
      </View>
    </View>
  );
}

function createStyles(theme: AppTheme) {
  const { colors } = theme;
  return StyleSheet.create({
    wrap: {
      flex: 1,
      alignItems: 'center',
      justifyContent: 'center',
      paddingHorizontal: spacing.lg,
    },
    card: {
      width: '100%',
      maxWidth: 360,
      backgroundColor: colors.surface,
      borderRadius: radius.lg,
      padding: spacing.xl,
      borderWidth: StyleSheet.hairlineWidth,
      borderColor: colors.border,
      gap: spacing.md,
    },
    title: {
      color: colors.text,
      fontSize: typography.subtitle,
      fontWeight: '600',
      textAlign: 'center',
    },
    subtitle: {
      color: colors.textSecondary,
      fontSize: typography.caption,
      textAlign: 'center',
      marginTop: -spacing.xs,
    },
    progressTrack: {
      height: 4,
      borderRadius: 2,
      backgroundColor: colors.surfaceLight,
      overflow: 'hidden',
      marginTop: spacing.xs,
    },
    progressFill: {
      height: '100%',
      borderRadius: 2,
      backgroundColor: colors.primary,
    },
    stepCounter: {
      color: colors.textMuted,
      fontSize: typography.caption,
      textAlign: 'right',
    },
    steps: {
      gap: spacing.sm,
      marginTop: spacing.xs,
    },
    stepRow: {
      flexDirection: 'row',
      alignItems: 'center',
      gap: spacing.sm,
    },
    activeDot: {
      width: 12,
      height: 12,
      borderRadius: 6,
      backgroundColor: colors.primary,
      marginHorizontal: 4,
    },
    pendingDot: {
      width: 12,
      height: 12,
      borderRadius: 6,
      borderWidth: 1.5,
      borderColor: colors.textMuted,
      marginHorizontal: 4,
    },
    stepLabel: {
      flex: 1,
      fontSize: typography.body,
    },
    stepLabelDone: {
      color: colors.textSecondary,
    },
    stepLabelActive: {
      color: colors.text,
      fontWeight: '500',
    },
    stepLabelPending: {
      color: colors.textMuted,
    },
    hint: {
      color: colors.textMuted,
      fontSize: typography.caption,
      textAlign: 'center',
      marginTop: spacing.xs,
    },
  });
}
