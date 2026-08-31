import { StyleSheet, Text, View } from 'react-native';
import type { AppTheme } from '../contexts/ThemeContext';
import { spacing, typography } from '../constants/theme';
import { useThemedStyles } from '../hooks/useThemedStyles';
import { PrimaryButton } from './PrimaryButton';

interface EmptyStateProps {
  title?: string;
  message: string;
  actionLabel?: string;
  onAction?: () => void;
}

export function EmptyState({
  title = '暂无数据',
  message,
  actionLabel,
  onAction,
}: EmptyStateProps) {
  const styles = useThemedStyles(createStyles);

  return (
    <View style={styles.container}>
      <Text style={styles.icon}>📭</Text>
      <Text style={styles.title}>{title}</Text>
      <Text style={styles.message}>{message}</Text>
      {actionLabel && onAction && (
        <PrimaryButton title={actionLabel} onPress={onAction} style={styles.btn} />
      )}
    </View>
  );
}

function createStyles(theme: AppTheme) {
  const { colors } = theme;
  return StyleSheet.create({
    container: {
      flex: 1,
      alignItems: 'center',
      justifyContent: 'center',
      padding: spacing.xl,
    },
    icon: {
      fontSize: 48,
      marginBottom: spacing.md,
    },
    title: {
      fontSize: typography.subtitle,
      fontWeight: '700',
      color: colors.text,
      marginBottom: spacing.sm,
    },
    message: {
      fontSize: typography.body,
      color: colors.textSecondary,
      textAlign: 'center',
      lineHeight: 22,
    },
    btn: {
      marginTop: spacing.lg,
      minWidth: 160,
    },
  });
}
