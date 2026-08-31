import { Ionicons } from '@expo/vector-icons';
import { useEffect, useRef } from 'react';
import { Animated, Easing, StyleSheet, Text, View } from 'react-native';
import type { AppTheme } from '../contexts/ThemeContext';
import { useTheme } from '../contexts/ThemeContext';
import { radius, spacing, typography } from '../constants/theme';
import { useThemedStyles } from '../hooks/useThemedStyles';
import { AppImage } from './AppImage';
import { StagedLoadingView } from './StagedLoadingView';
import type { StagedProgressStage } from '../hooks/useStagedProgress';

interface RecognitionLoadingViewProps {
  imageUri: string;
  stages: readonly StagedProgressStage[];
  activeIndex: number;
  completedCount: number;
  subtitle?: string;
  hint?: string;
  waitingOnLastStage?: boolean;
}

function ScanFrame({ imageUri }: { imageUri: string }) {
  const { colors } = useTheme();
  const styles = useThemedStyles(createScanStyles);
  const scanY = useRef(new Animated.Value(0)).current;
  const pulse = useRef(new Animated.Value(0.55)).current;
  const glow = useRef(new Animated.Value(0.35)).current;

  useEffect(() => {
    const scanLoop = Animated.loop(
      Animated.sequence([
        Animated.timing(scanY, {
          toValue: 1,
          duration: 2400,
          easing: Easing.inOut(Easing.quad),
          useNativeDriver: true,
        }),
        Animated.timing(scanY, {
          toValue: 0,
          duration: 2400,
          easing: Easing.inOut(Easing.quad),
          useNativeDriver: true,
        }),
      ]),
    );
    const pulseLoop = Animated.loop(
      Animated.sequence([
        Animated.timing(pulse, { toValue: 1, duration: 900, useNativeDriver: true }),
        Animated.timing(pulse, { toValue: 0.55, duration: 900, useNativeDriver: true }),
      ]),
    );
    const glowLoop = Animated.loop(
      Animated.sequence([
        Animated.timing(glow, { toValue: 0.85, duration: 1200, useNativeDriver: true }),
        Animated.timing(glow, { toValue: 0.35, duration: 1200, useNativeDriver: true }),
      ]),
    );
    scanLoop.start();
    pulseLoop.start();
    glowLoop.start();
    return () => {
      scanLoop.stop();
      pulseLoop.stop();
      glowLoop.stop();
    };
  }, [glow, pulse, scanY]);

  const translateY = scanY.interpolate({
    inputRange: [0, 1],
    outputRange: [8, 220],
  });

  return (
    <View style={styles.frameWrap}>
      <Animated.View style={[styles.glowRing, { opacity: glow }]} />
      <View style={styles.frame}>
        <AppImage uri={imageUri} style={styles.image} resizeMode="cover" />
        <View style={styles.overlay} pointerEvents="none">
          <View style={[styles.corner, styles.cornerTL]} />
          <View style={[styles.corner, styles.cornerTR]} />
          <View style={[styles.corner, styles.cornerBL]} />
          <View style={[styles.corner, styles.cornerBR]} />
          <Animated.View
            style={[
              styles.scanLine,
              { transform: [{ translateY }], shadowColor: colors.primary },
            ]}
          />
          <Animated.View style={[styles.scanBand, { transform: [{ translateY }], opacity: pulse }]} />
        </View>
      </View>
      <View style={styles.badge}>
        <Ionicons name="sparkles" size={14} color={colors.primary} />
        <Text style={styles.badgeText}>AI 识物</Text>
      </View>
    </View>
  );
}

export function RecognitionLoadingView({
  imageUri,
  stages,
  activeIndex,
  completedCount,
  subtitle,
  hint,
  waitingOnLastStage = false,
}: RecognitionLoadingViewProps) {
  return (
    <View style={{ flex: 1 }}>
      <ScanFrame imageUri={imageUri} />
      <StagedLoadingView
        stages={stages}
        activeIndex={activeIndex}
        completedCount={completedCount}
        title="正在识别商品"
        subtitle={subtitle}
        hint={hint}
        waitingOnLastStage={waitingOnLastStage}
      />
    </View>
  );
}

function createScanStyles(theme: AppTheme) {
  const { colors } = theme;
  return StyleSheet.create({
    frameWrap: {
      alignItems: 'center',
      paddingTop: spacing.md,
      paddingHorizontal: spacing.lg,
      marginBottom: spacing.sm,
    },
    glowRing: {
      position: 'absolute',
      top: spacing.md + 6,
      width: '92%',
      maxWidth: 340,
      height: 248,
      borderRadius: radius.lg + 4,
      backgroundColor: colors.primaryMuted,
    },
    frame: {
      width: '100%',
      maxWidth: 320,
      height: 240,
      borderRadius: radius.lg,
      overflow: 'hidden',
      backgroundColor: colors.surfaceLight,
      borderWidth: 1,
      borderColor: colors.primaryBorder,
    },
    image: {
      width: '100%',
      height: '100%',
    },
    overlay: {
      ...StyleSheet.absoluteFillObject,
    },
    corner: {
      position: 'absolute',
      width: 22,
      height: 22,
      borderColor: colors.primary,
    },
    cornerTL: {
      top: 10,
      left: 10,
      borderTopWidth: 3,
      borderLeftWidth: 3,
      borderTopLeftRadius: 4,
    },
    cornerTR: {
      top: 10,
      right: 10,
      borderTopWidth: 3,
      borderRightWidth: 3,
      borderTopRightRadius: 4,
    },
    cornerBL: {
      bottom: 10,
      left: 10,
      borderBottomWidth: 3,
      borderLeftWidth: 3,
      borderBottomLeftRadius: 4,
    },
    cornerBR: {
      bottom: 10,
      right: 10,
      borderBottomWidth: 3,
      borderRightWidth: 3,
      borderBottomRightRadius: 4,
    },
    scanLine: {
      position: 'absolute',
      left: 12,
      right: 12,
      height: 2,
      backgroundColor: colors.primary,
      shadowOpacity: 0.9,
      shadowRadius: 8,
      shadowOffset: { width: 0, height: 0 },
      elevation: 4,
    },
    scanBand: {
      position: 'absolute',
      left: 0,
      right: 0,
      height: 56,
      marginTop: -24,
      backgroundColor: colors.primarySoft,
    },
    badge: {
      flexDirection: 'row',
      alignItems: 'center',
      gap: 6,
      marginTop: spacing.md,
      paddingHorizontal: spacing.md,
      paddingVertical: 6,
      borderRadius: radius.sm,
      backgroundColor: colors.primaryMuted,
    },
    badgeText: {
      color: colors.primary,
      fontSize: typography.caption,
      fontWeight: '700',
    },
  });
}
