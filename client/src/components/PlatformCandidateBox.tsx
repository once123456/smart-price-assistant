import { Ionicons } from '@expo/vector-icons';
import { Pressable, ScrollView, StyleSheet, Text, View } from 'react-native';
import type { AppTheme } from '../contexts/ThemeContext';
import { useTheme } from '../contexts/ThemeContext';
import { getPlatformTheme } from '../constants/platforms';
import { radius, spacing, typography } from '../constants/theme';
import { useThemedStyles } from '../hooks/useThemedStyles';
import type { PlatformSummary } from '../types/platformSummary';

interface PlatformCandidateBoxProps {
  selected: PlatformSummary[];
  onRemove: (platformKey: string) => void;
}

export function PlatformCandidateBox({ selected, onRemove }: PlatformCandidateBoxProps) {
  const { colors } = useTheme();
  const styles = useThemedStyles(createStyles);
  const filled = selected.length > 0;

  return (
    <View style={styles.wrap}>
      <Text style={styles.label}>
        {filled ? `已选 ${selected.length} 个平台` : '尚未选择平台'}
      </Text>

      {filled ? (
        <ScrollView
          horizontal
          showsHorizontalScrollIndicator={false}
          contentContainerStyle={styles.chipRow}
        >
          {selected.map((item) => {
            const theme = getPlatformTheme(item.platformKey, colors.primary);
            return (
              <View
                key={item.platformKey}
                style={[styles.chip, { backgroundColor: theme.muted, borderColor: theme.accent }]}
              >
                <Text style={[styles.chipLabel, { color: theme.accent }]}>
                  {item.platformLabel}
                </Text>
                <Pressable
                  onPress={() => onRemove(item.platformKey)}
                  hitSlop={8}
                  accessibilityLabel={`移除${item.platformLabel}`}
                  style={({ pressed }) => pressed && styles.pressed}
                >
                  <Ionicons name="close" size={16} color={theme.accent} />
                </Pressable>
              </View>
            );
          })}
        </ScrollView>
      ) : (
        <Text style={styles.hint}>左右滑动浏览，上滑加入或下滑移出</Text>
      )}
    </View>
  );
}

function createStyles(theme: AppTheme) {
  const { colors } = theme;
  return StyleSheet.create({
    wrap: {
      marginBottom: spacing.xs,
      gap: spacing.sm,
    },
    label: {
      fontSize: typography.caption,
      fontWeight: '700',
      color: colors.textMuted,
    },
    chipRow: {
      gap: spacing.sm,
    },
    chip: {
      flexDirection: 'row',
      alignItems: 'center',
      gap: spacing.xs,
      paddingLeft: spacing.md,
      paddingRight: spacing.sm,
      paddingVertical: spacing.sm,
      borderRadius: radius.full,
      borderWidth: 1,
    },
    chipLabel: {
      fontSize: typography.caption,
      fontWeight: '700',
    },
    hint: {
      fontSize: typography.small,
      color: colors.textMuted,
    },
    pressed: {
      opacity: 0.7,
    },
  });
}
