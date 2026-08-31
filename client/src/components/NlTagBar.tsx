import { Ionicons } from '@expo/vector-icons';
import { Pressable, ScrollView, StyleSheet, Text, View } from 'react-native';
import type { AppTheme } from '../contexts/ThemeContext';
import { useTheme } from '../contexts/ThemeContext';
import { radius, spacing, typography } from '../constants/theme';
import { useThemedStyles } from '../hooks/useThemedStyles';
import type { NlSearchTag } from '../types/filter';

interface NlTagBarProps {
  tags: NlSearchTag[];
  onRemove: (tagId: string) => void;
}

export function NlTagBar({ tags, onRemove }: NlTagBarProps) {
  const { colors } = useTheme();
  const styles = useThemedStyles(createStyles);

  if (!tags.length) return null;

  return (
    <ScrollView
      horizontal
      showsHorizontalScrollIndicator={false}
      contentContainerStyle={styles.row}
      style={styles.wrap}
    >
      {tags.map((tag) => (
        <View key={tag.id} style={styles.chip}>
          <Text style={styles.chipText} numberOfLines={1}>
            {tag.label}
          </Text>
          <Pressable
            onPress={() => onRemove(tag.id)}
            hitSlop={8}
            accessibilityLabel={`删除 ${tag.label}`}
          >
            <Ionicons name="close-circle" size={16} color={colors.textMuted} />
          </Pressable>
        </View>
      ))}
    </ScrollView>
  );
}

function createStyles(theme: AppTheme) {
  const { colors } = theme;
  return StyleSheet.create({
    wrap: {
      maxHeight: 44,
    },
    row: {
      flexDirection: 'row',
      alignItems: 'center',
      gap: spacing.xs,
      paddingHorizontal: spacing.md,
      paddingBottom: spacing.sm,
    },
    chip: {
      flexDirection: 'row',
      alignItems: 'center',
      gap: 4,
      paddingVertical: 6,
      paddingLeft: spacing.sm,
      paddingRight: 6,
      borderRadius: radius.full,
      backgroundColor: colors.background,
      borderWidth: 1,
      borderColor: colors.border,
      maxWidth: 160,
    },
    chipText: {
      fontSize: typography.caption,
      color: colors.text,
      flexShrink: 1,
    },
  });
}
