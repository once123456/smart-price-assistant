import { StyleSheet, Text, View } from 'react-native';
import type { AppTheme } from '../contexts/ThemeContext';
import { spacing, typography } from '../constants/theme';
import { useThemedStyles } from '../hooks/useThemedStyles';
import { HeaderIconButton } from './ScreenHeader';

interface SheetHeaderProps {
  title: string;
  subtitle?: string;
  onClose: () => void;
}

/** 底部弹层 / Modal 顶部标题栏 */
export function SheetHeader({ title, subtitle, onClose }: SheetHeaderProps) {
  const styles = useThemedStyles(createStyles);

  return (
    <View style={styles.wrap}>
      <View style={styles.grab} />
      <View style={styles.row}>
        <View style={styles.titles}>
          <Text style={styles.title}>{title}</Text>
          {subtitle ? (
            <Text style={styles.subtitle} numberOfLines={2}>
              {subtitle}
            </Text>
          ) : null}
        </View>
        <HeaderIconButton
          icon="close"
          onPress={onClose}
          accessibilityLabel="关闭"
        />
      </View>
    </View>
  );
}

function createStyles(theme: AppTheme) {
  const { colors } = theme;
  return StyleSheet.create({
    wrap: {
      borderBottomWidth: StyleSheet.hairlineWidth,
      borderBottomColor: colors.border,
      paddingBottom: spacing.sm,
      marginBottom: spacing.md,
    },
    grab: {
      width: 36,
      height: 4,
      borderRadius: 2,
      backgroundColor: colors.border,
      alignSelf: 'center',
      marginBottom: spacing.md,
    },
    row: {
      flexDirection: 'row',
      alignItems: 'flex-start',
      gap: spacing.sm,
    },
    titles: {
      flex: 1,
      minWidth: 0,
    },
    title: {
      fontSize: typography.subtitle,
      fontWeight: '700',
      color: colors.text,
    },
    subtitle: {
      fontSize: typography.small,
      color: colors.textMuted,
      marginTop: 4,
      lineHeight: 18,
    },
  });
}
