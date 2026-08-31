import { StyleSheet, Text, View } from 'react-native';
import type { AppTheme } from '../contexts/ThemeContext';
import { spacing, typography } from '../constants/theme';
import { useThemedStyles } from '../hooks/useThemedStyles';
import { PrimaryButton } from './PrimaryButton';

interface ErrorStateProps {
  title?: string;
  message: string;
  onRetry?: () => void;
  onBack?: () => void;
}

export function ErrorState({
  title = '出错了',
  message,
  onRetry,
  onBack,
}: ErrorStateProps) {
  const styles = useThemedStyles(createStyles);

  return (
    <View style={styles.container}>
      <Text style={styles.title}>{title}</Text>
      <Text style={styles.message}>{message}</Text>
      <View style={styles.actions}>
        {onRetry && (
          <PrimaryButton title="重试" onPress={onRetry} style={styles.button} />
        )}
        {onBack && (
          <PrimaryButton
            title="返回"
            onPress={onBack}
            variant="outline"
            style={styles.button}
          />
        )}
      </View>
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
      backgroundColor: colors.background,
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
      lineHeight: 24,
      marginBottom: spacing.xl,
    },
    actions: {
      width: '100%',
      gap: spacing.md,
    },
    button: {
      width: '100%',
    },
  });
}
