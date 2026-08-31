import { Ionicons } from '@expo/vector-icons';
import { Pressable, ScrollView, StyleSheet, Text, View } from 'react-native';
import type { AppTheme } from '../contexts/ThemeContext';
import { useTheme } from '../contexts/ThemeContext';
import { spacing, typography } from '../constants/theme';
import { useThemedStyles } from '../hooks/useThemedStyles';
import type { SortOrder, SortType } from '../types/product';

const SORT_OPTIONS: { value: SortType; label: string }[] = [
  { value: 'recommend', label: '综合推荐' },
  { value: 'price_asc', label: '价格' },
  { value: 'sales', label: '销量' },
  { value: 'rating', label: '好评' },
  { value: 'near_history_low', label: '近历史低价' },
];

interface SortChipsProps {
  value: SortType;
  sortOrder: SortOrder;
  onChange: (sort: SortType) => void;
  onSortOrderChange: (order: SortOrder) => void;
  resultCount?: number;
}

export function SortChips({
  value,
  sortOrder,
  onChange,
  onSortOrderChange,
  resultCount,
}: SortChipsProps) {
  const { colors } = useTheme();
  const styles = useThemedStyles(createStyles);
  const activeLabel = SORT_OPTIONS.find((o) => o.value === value)?.label ?? '综合推荐';
  const orderIcon = sortOrder === 'desc' ? 'arrow-down' : 'arrow-up';
  const orderA11y =
    sortOrder === 'desc' ? '切换为从小到大' : '切换为大到小';

  const toggleOrder = () => {
    onSortOrderChange(sortOrder === 'desc' ? 'asc' : 'desc');
  };

  return (
    <View style={styles.wrap}>
      <View style={styles.metaRow}>
        {resultCount != null && (
          <Text style={styles.resultCount}>
            共 <Text style={styles.resultCountBold}>{resultCount}</Text> 件商品
          </Text>
        )}
        <View style={styles.sortTrigger}>
          <Text style={styles.sortLabel}>排序：</Text>
          <Text style={styles.sortValue} numberOfLines={1}>
            {activeLabel}
          </Text>
          <Pressable
            onPress={toggleOrder}
            style={({ pressed }) => [styles.orderBtn, pressed && styles.orderBtnPressed]}
            accessibilityRole="button"
            accessibilityLabel={orderA11y}
          >
            <Ionicons name={orderIcon} size={18} color={colors.primary} />
          </Pressable>
        </View>
      </View>

      <ScrollView
        horizontal
        showsHorizontalScrollIndicator={false}
        contentContainerStyle={styles.scroll}
      >
        {SORT_OPTIONS.map((opt) => {
          const active = value === opt.value;
          return (
            <Pressable
              key={opt.value}
              onPress={() => onChange(opt.value)}
              style={[styles.chip, active && styles.chipActive]}
            >
              <Text style={[styles.chipText, active && styles.chipTextActive]}>
                {opt.label}
              </Text>
            </Pressable>
          );
        })}
      </ScrollView>
    </View>
  );
}

function createStyles(theme: AppTheme) {
  const { colors } = theme;
  return StyleSheet.create({
    wrap: {
      backgroundColor: colors.surface,
      borderBottomWidth: StyleSheet.hairlineWidth,
      borderBottomColor: colors.border,
    },
    metaRow: {
      flexDirection: 'row',
      alignItems: 'center',
      justifyContent: 'space-between',
      paddingHorizontal: spacing.md,
      paddingTop: spacing.sm,
      paddingBottom: spacing.xs,
      gap: spacing.sm,
    },
    resultCount: {
      fontSize: typography.small,
      color: colors.textMuted,
      flexShrink: 1,
    },
    resultCountBold: {
      fontWeight: '700',
      color: colors.text,
    },
    sortTrigger: {
      flexDirection: 'row',
      alignItems: 'center',
      flexShrink: 0,
      maxWidth: '62%',
      gap: 4,
    },
    sortLabel: {
      fontSize: typography.small,
      color: colors.textMuted,
    },
    sortValue: {
      fontSize: typography.small,
      fontWeight: '600',
      color: colors.text,
      flexShrink: 1,
    },
    orderBtn: {
      alignItems: 'center',
      justifyContent: 'center',
      paddingHorizontal: 6,
      paddingVertical: 4,
      borderRadius: 4,
      borderWidth: 1,
      borderColor: colors.primary,
      backgroundColor: colors.primaryMuted,
      marginLeft: 2,
    },
    orderBtnPressed: {
      opacity: 0.85,
    },
    scroll: {
      paddingHorizontal: spacing.md,
      paddingBottom: spacing.sm,
      gap: spacing.sm,
    },
    chip: {
      paddingHorizontal: spacing.md,
      paddingVertical: 6,
      borderRadius: 4,
      backgroundColor: colors.background,
      borderWidth: 1,
      borderColor: colors.border,
      marginRight: spacing.sm,
    },
    chipActive: {
      backgroundColor: colors.primaryMuted,
      borderColor: colors.primary,
    },
    chipText: {
      fontSize: typography.small,
      color: colors.textSecondary,
      fontWeight: '500',
    },
    chipTextActive: {
      color: colors.primary,
      fontWeight: '700',
    },
  });
}
