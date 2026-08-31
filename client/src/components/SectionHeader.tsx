import { StyleSheet, Text, View, type ViewStyle } from 'react-native';
import type { AppTheme } from '../contexts/ThemeContext';
import { spacing, typography } from '../constants/theme';
import { useThemedStyles } from '../hooks/useThemedStyles';

interface SectionHeaderProps {
  title: string;
  subtitle?: string;
  size?: 'md' | 'sm';
  style?: ViewStyle;
}

/** 页面内区块标题，与 ScreenHeader 左侧强调条风格一致 */
export function SectionHeader({
  title,
  subtitle,
  size = 'md',
  style,
}: SectionHeaderProps) {
  const styles = useThemedStyles(createStyles);

  return (
    <View style={[styles.wrap, size === 'sm' && styles.wrapSm, style]}>
      <View style={[styles.bar, size === 'sm' && styles.barSm]} />
      <View style={styles.texts}>
        <Text style={[styles.title, size === 'sm' && styles.titleSm]}>{title}</Text>
        {subtitle ? (
          <Text style={styles.subtitle} numberOfLines={2}>
            {subtitle}
          </Text>
        ) : null}
      </View>
    </View>
  );
}

function createStyles(theme: AppTheme) {
  const { colors } = theme;
  return StyleSheet.create({
    wrap: {
      flexDirection: 'row',
      alignItems: 'center',
      gap: spacing.sm,
      marginBottom: spacing.md,
    },
    wrapSm: {
      marginBottom: spacing.sm,
    },
    bar: {
      width: 3,
      height: 16,
      borderRadius: 2,
      backgroundColor: colors.primary,
    },
    barSm: {
      height: 14,
    },
    texts: {
      flex: 1,
      minWidth: 0,
    },
    title: {
      fontSize: typography.subtitle,
      fontWeight: '700',
      color: colors.text,
    },
    titleSm: {
      fontSize: typography.body,
    },
    subtitle: {
      fontSize: typography.small,
      color: colors.textMuted,
      marginTop: 2,
      lineHeight: 18,
    },
  });
}
