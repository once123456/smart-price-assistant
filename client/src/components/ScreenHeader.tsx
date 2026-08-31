import { Ionicons } from '@expo/vector-icons';
import type { ReactNode } from 'react';
import { Pressable, StyleSheet, Text, View, type ViewStyle } from 'react-native';
import { useSafeAreaInsets } from 'react-native-safe-area-context';
import type { AppTheme } from '../contexts/ThemeContext';
import { useTheme } from '../contexts/ThemeContext';
import { radius, spacing, typography } from '../constants/theme';
import { useThemedStyles } from '../hooks/useThemedStyles';

/** 标题栏内容区固定高度（不含安全区） */
export const HEADER_CONTENT_HEIGHT = 48;

export type ScreenHeaderVariant = 'stack' | 'tab' | 'overlay';

interface ScreenHeaderProps {
  title: string;
  subtitle?: string;
  onBack?: () => void;
  variant?: ScreenHeaderVariant;
  rightAction?: ReactNode;
  borderless?: boolean;
  style?: ViewStyle;
}

export function ScreenHeader({
  title,
  subtitle,
  onBack,
  variant = 'stack',
  rightAction,
  borderless,
  style,
}: ScreenHeaderProps) {
  const styles = useThemedStyles(createStyles);
  const insets = useSafeAreaInsets();
  const isTab = variant === 'tab';
  const showBack = variant === 'stack' && onBack != null;
  const isOverlay = variant === 'overlay';

  return (
    <View
      style={[
        styles.container,
        isOverlay ? styles.containerOverlay : styles.containerSolid,
        !borderless && !isOverlay && styles.containerBorder,
        { paddingTop: insets.top },
        style,
      ]}
    >
      <View style={styles.bar}>
        {showBack ? (
          <HeaderIconButton icon="chevron-back" onPress={onBack} overlay={isOverlay} />
        ) : !isTab ? (
          <View style={styles.sidePlaceholder} />
        ) : null}

        <View style={[styles.titles, isTab && styles.titlesTab]}>
          <Text
            style={[
              styles.title,
              variant === 'tab' && styles.titleTab,
              isOverlay && styles.titleOverlay,
            ]}
            numberOfLines={1}
          >
            {title}
          </Text>
          {subtitle ? (
            <Text
              style={[styles.subtitle, isOverlay && styles.subtitleOverlay]}
              numberOfLines={1}
            >
              {subtitle}
            </Text>
          ) : null}
        </View>

        {rightAction ? (
          <View style={styles.right}>{rightAction}</View>
        ) : !isTab ? (
          <View style={styles.sidePlaceholder} />
        ) : null}
      </View>
    </View>
  );
}

interface HeaderIconButtonProps {
  icon: keyof typeof Ionicons.glyphMap;
  onPress: () => void;
  overlay?: boolean;
  accessibilityLabel?: string;
}

export function HeaderIconButton({
  icon,
  onPress,
  overlay,
  accessibilityLabel,
}: HeaderIconButtonProps) {
  const { colors } = useTheme();
  const styles = useThemedStyles(createStyles);

  return (
    <Pressable
      onPress={onPress}
      hitSlop={10}
      accessibilityRole="button"
      accessibilityLabel={accessibilityLabel}
      style={({ pressed }) => [
        styles.iconBtn,
        overlay ? styles.iconBtnOverlay : styles.iconBtnSolid,
        pressed && styles.iconBtnPressed,
      ]}
    >
      <Ionicons
        name={icon}
        size={22}
        color={colors.text}
      />
    </Pressable>
  );
}

interface HeaderTextButtonProps {
  label: string;
  onPress: () => void;
}

export function HeaderTextButton({ label, onPress }: HeaderTextButtonProps) {
  const styles = useThemedStyles(createStyles);

  return (
    <Pressable
      onPress={onPress}
      hitSlop={8}
      style={({ pressed }) => [styles.textBtn, pressed && styles.iconBtnPressed]}
    >
      <Text style={styles.textBtnLabel}>{label}</Text>
    </Pressable>
  );
}

function createStyles(theme: AppTheme) {
  const { colors } = theme;
  return StyleSheet.create({
    container: {
      paddingHorizontal: spacing.md,
      paddingBottom: spacing.sm,
    },
    containerSolid: {
      backgroundColor: colors.background,
    },
    containerOverlay: {
      backgroundColor: 'transparent',
    },
    containerBorder: {
      borderBottomWidth: StyleSheet.hairlineWidth,
      borderBottomColor: colors.border,
    },
    bar: {
      flexDirection: 'row',
      alignItems: 'center',
      minHeight: HEADER_CONTENT_HEIGHT,
      gap: spacing.sm,
    },
    sidePlaceholder: {
      width: 40,
    },
    iconBtn: {
      width: 40,
      height: 40,
      borderRadius: radius.sm,
      alignItems: 'center',
      justifyContent: 'center',
    },
    iconBtnSolid: {
      backgroundColor: colors.surfaceLight,
      borderWidth: 1,
      borderColor: colors.border,
    },
    iconBtnOverlay: {
      backgroundColor: colors.overlay,
      borderWidth: 1,
      borderColor: 'rgba(148, 163, 184, 0.35)',
    },
    iconBtnPressed: {
      opacity: 0.85,
    },
    titles: {
      flex: 1,
      minWidth: 0,
    },
    titlesTab: {
      paddingLeft: 0,
    },
    title: {
      fontSize: typography.subtitle,
      fontWeight: '700',
      color: colors.text,
    },
    titleTab: {
      fontSize: typography.title,
      fontWeight: '800',
      letterSpacing: -0.3,
    },
    titleOverlay: {
      color: colors.text,
    },
    subtitle: {
      fontSize: typography.small,
      color: colors.textMuted,
      marginTop: 2,
    },
    subtitleOverlay: {
      color: colors.textSecondary,
    },
    right: {
      minWidth: 40,
      alignItems: 'flex-end',
      justifyContent: 'center',
    },
    textBtn: {
      paddingHorizontal: spacing.sm,
      paddingVertical: spacing.xs,
    },
    textBtnLabel: {
      fontSize: typography.caption,
      fontWeight: '600',
      color: colors.primary,
    },
  });
}
