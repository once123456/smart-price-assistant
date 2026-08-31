import { Ionicons } from '@expo/vector-icons';
import { ActivityIndicator, Pressable, StyleSheet, Text, View } from 'react-native';
import type { AppTheme } from '../contexts/ThemeContext';
import { useTheme } from '../contexts/ThemeContext';
import { radius, spacing, typography } from '../constants/theme';
import { useThemedStyles } from '../hooks/useThemedStyles';

interface PriceAlertRowProps {
  enabled: boolean;
  targetPrice: number;
  loading?: boolean;
  onPress: () => void;
  /** inline：嵌入区块，无外卡片边距 */
  variant?: 'card' | 'inline';
}

export function PriceAlertRow({
  enabled,
  targetPrice,
  loading,
  onPress,
  variant = 'card',
}: PriceAlertRowProps) {
  const { colors } = useTheme();
  const styles = useThemedStyles(createStyles);

  return (
    <Pressable
      style={({ pressed }) => [
        styles.row,
        variant === 'inline' ? styles.rowInline : styles.rowCard,
        pressed && styles.pressed,
      ]}
      onPress={onPress}
      disabled={loading}
    >
      <View style={styles.left}>
        <Ionicons
          name={enabled ? 'notifications' : 'notifications-outline'}
          size={22}
          color={enabled ? colors.primary : colors.textMuted}
        />
        <View>
          <Text style={styles.title}>降价提醒</Text>
          <Text style={styles.sub}>
            {enabled
              ? `已订阅，目标价 ¥${targetPrice}`
              : `有望降至 ¥${targetPrice}，点击开启提醒`}
          </Text>
        </View>
      </View>
      {loading ? (
        <ActivityIndicator color={colors.primary} />
      ) : (
        <Ionicons
          name="chevron-forward"
          size={18}
          color={colors.textMuted}
        />
      )}
    </Pressable>
  );
}

function createStyles(theme: AppTheme) {
  const { colors } = theme;
  return StyleSheet.create({
    row: {
      flexDirection: 'row',
      alignItems: 'center',
      justifyContent: 'space-between',
    },
    rowCard: {
      backgroundColor: colors.surface,
      borderRadius: radius.lg,
      padding: spacing.lg,
      marginBottom: spacing.lg,
      borderWidth: 1,
      borderColor: colors.border,
    },
    rowInline: {
      paddingVertical: spacing.md,
      borderTopWidth: StyleSheet.hairlineWidth,
      borderTopColor: colors.border,
    },
    pressed: {
      opacity: 0.9,
    },
    left: {
      flexDirection: 'row',
      alignItems: 'center',
      gap: spacing.md,
      flex: 1,
    },
    title: {
      fontSize: typography.body,
      fontWeight: '600',
      color: colors.text,
    },
    sub: {
      fontSize: typography.small,
      color: colors.textMuted,
      marginTop: 2,
    },
  });
}
