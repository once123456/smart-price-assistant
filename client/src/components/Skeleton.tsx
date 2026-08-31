import { useEffect, useRef } from 'react';
import { Animated, StyleSheet, View, type ViewStyle } from 'react-native';
import type { AppTheme } from '../contexts/ThemeContext';
import { radius } from '../constants/theme';
import { useThemedStyles } from '../hooks/useThemedStyles';

interface SkeletonProps {
  width?: number | `${number}%`;
  height?: number;
  style?: ViewStyle;
  borderRadius?: number;
}

export function Skeleton({
  width = '100%',
  height = 16,
  style,
  borderRadius = radius.sm,
}: SkeletonProps) {
  const styles = useThemedStyles(createStyles);
  const opacity = useRef(new Animated.Value(0.4)).current;

  useEffect(() => {
    const loop = Animated.loop(
      Animated.sequence([
        Animated.timing(opacity, { toValue: 0.9, duration: 600, useNativeDriver: true }),
        Animated.timing(opacity, { toValue: 0.4, duration: 600, useNativeDriver: true }),
      ]),
    );
    loop.start();
    return () => loop.stop();
  }, [opacity]);

  return (
    <Animated.View
      style={[
        styles.base,
        { width, height, borderRadius, opacity },
        style,
      ]}
    />
  );
}

export function SkeletonCard() {
  return <SkeletonListRow />;
}

export function SkeletonListRow() {
  const styles = useThemedStyles(createStyles);

  return (
    <View style={styles.listRow}>
      <Skeleton width={92} height={92} borderRadius={radius.sm} />
      <View style={styles.listBody}>
        <Skeleton height={14} width="90%" />
        <Skeleton height={12} width="50%" style={{ marginTop: 8 }} />
        <Skeleton height={20} width="38%" style={{ marginTop: 8 }} />
        <Skeleton height={12} width="60%" style={{ marginTop: 8 }} />
      </View>
    </View>
  );
}

function createStyles(theme: AppTheme) {
  const { colors } = theme;
  return StyleSheet.create({
    base: {
      backgroundColor: colors.surfaceLight,
    },
    card: {
      flexDirection: 'row',
      padding: 12,
      gap: 12,
      backgroundColor: colors.surface,
      borderRadius: radius.md,
      marginBottom: 8,
    },
    cardBody: {
      flex: 1,
      justifyContent: 'center',
    },
    listRow: {
      flexDirection: 'row',
      alignItems: 'flex-start',
      padding: 16,
      gap: 8,
      backgroundColor: colors.surface,
      borderBottomWidth: StyleSheet.hairlineWidth,
      borderBottomColor: colors.border,
    },
    listBody: {
      flex: 1,
      justifyContent: 'flex-start',
    },
  });
}
