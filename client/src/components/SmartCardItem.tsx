import { Ionicons } from '@expo/vector-icons';
import { Pressable, StyleSheet, Text, View } from 'react-native';
import type { AppTheme } from '../contexts/ThemeContext';
import { useTheme } from '../contexts/ThemeContext';
import { radius, spacing, typography } from '../constants/theme';
import { useThemedStyles } from '../hooks/useThemedStyles';
import type { SmartCard } from '../types/smartCard';

const ICON_MAP: Record<string, keyof typeof Ionicons.glyphMap> = {
  pricetag: 'pricetag',
  'shield-checkmark': 'shield-checkmark',
  sparkles: 'sparkles',
  'trending-up': 'trending-up',
  options: 'options',
  flame: 'flame',
};

interface SmartCardItemProps {
  card: SmartCard;
  onPress: () => void;
  layout?: 'scroll' | 'grid';
}

export function SmartCardItem({ card, onPress, layout = 'scroll' }: SmartCardItemProps) {
  const { colors } = useTheme();
  const styles = useThemedStyles(createStyles);
  const iconName = ICON_MAP[card.icon ?? ''] ?? 'bulb';
  const isGrid = layout === 'grid';

  return (
    <Pressable
      onPress={onPress}
      style={({ pressed }) => [
        isGrid ? styles.gridCard : styles.scrollCard,
        pressed && styles.pressed,
      ]}
    >
      <View style={[styles.iconWrap, isGrid && styles.iconWrapGrid]}>
        <Ionicons name={iconName} size={isGrid ? 24 : 22} color={colors.primary} />
      </View>
      <Text style={[styles.title, isGrid && styles.titleGrid]} numberOfLines={2}>
        {card.title}
      </Text>
      {card.subtitle ? (
        <Text style={[styles.subtitle, isGrid && styles.subtitleGrid]} numberOfLines={1}>
          {card.subtitle}
        </Text>
      ) : null}
    </Pressable>
  );
}

const CARD_WIDTH = 148;

function createStyles(theme: AppTheme) {
  const { colors } = theme;
  return StyleSheet.create({
    scrollCard: {
      width: CARD_WIDTH,
      backgroundColor: colors.background,
      borderRadius: radius.md,
      padding: spacing.md,
      marginRight: spacing.sm,
      borderWidth: 1,
      borderColor: colors.border,
    },
    gridCard: {
      width: '31.5%',
      alignItems: 'center',
      paddingVertical: spacing.sm,
      paddingHorizontal: spacing.xs,
      marginBottom: spacing.sm,
    },
    pressed: {
      opacity: 0.88,
    },
    iconWrap: {
      width: 40,
      height: 40,
      borderRadius: 20,
      backgroundColor: colors.primaryMuted,
      alignItems: 'center',
      justifyContent: 'center',
      marginBottom: spacing.sm,
    },
    iconWrapGrid: {
      width: 48,
      height: 48,
      borderRadius: radius.md,
      marginBottom: spacing.xs,
    },
    title: {
      fontSize: typography.caption,
      fontWeight: '700',
      color: colors.text,
      lineHeight: 18,
    },
    titleGrid: {
      fontSize: typography.small,
      fontWeight: '600',
      textAlign: 'center',
      lineHeight: 16,
    },
    subtitle: {
      fontSize: typography.small,
      color: colors.textMuted,
      marginTop: spacing.xs,
    },
    subtitleGrid: {
      fontSize: 10,
      textAlign: 'center',
      marginTop: 2,
    },
  });
}

export const SMART_CARD_WIDTH = CARD_WIDTH + spacing.md;
