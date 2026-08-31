import { Ionicons } from '@expo/vector-icons';
import { useState } from 'react';
import {
  ActivityIndicator,
  Pressable,
  StyleSheet,
  TextInput,
  View,
} from 'react-native';
import type { AppTheme } from '../contexts/ThemeContext';
import { useTheme } from '../contexts/ThemeContext';
import { radius, spacing, typography } from '../constants/theme';
import { useThemedStyles } from '../hooks/useThemedStyles';

interface NlSearchBarProps {
  loading?: boolean;
  onSearch: (query: string) => void;
  embedded?: boolean;
}

export function NlSearchBar({ loading, onSearch, embedded }: NlSearchBarProps) {
  const { colors } = useTheme();
  const styles = useThemedStyles(createStyles);
  const [query, setQuery] = useState('');

  const submit = () => {
    const q = query.trim();
    if (!q || loading) return;
    onSearch(q);
    setQuery('');
  };

  return (
    <View style={[styles.wrap, embedded && styles.wrapEmbedded]}>
      <View style={styles.searchBox}>
        <Ionicons name="search" size={20} color={colors.textMuted} style={styles.searchIcon} />
        <TextInput
          style={styles.input}
          value={query}
          onChangeText={setQuery}
          placeholder="用自然语言搜索或筛选"
          placeholderTextColor={colors.textMuted}
          returnKeyType="search"
          onSubmitEditing={submit}
        />
        {query.length > 0 && !loading && (
          <Pressable onPress={() => setQuery('')} hitSlop={8} style={styles.clearBtn}>
            <Ionicons name="close-circle" size={18} color={colors.textMuted} />
          </Pressable>
        )}
      </View>
      <Pressable
        onPress={submit}
        disabled={!query.trim() || loading}
        style={({ pressed }) => [
          styles.searchBtn,
          (!query.trim() || loading) && styles.searchBtnDisabled,
          pressed && query.trim() && !loading && styles.searchBtnPressed,
        ]}
      >
        {loading ? (
          <ActivityIndicator size="small" color={colors.text} />
        ) : (
          <Ionicons name="search" size={22} color={colors.text} />
        )}
      </Pressable>
    </View>
  );
}

function createStyles(theme: AppTheme) {
  const { colors } = theme;
  return StyleSheet.create({
    wrap: {
      flexDirection: 'row',
      alignItems: 'stretch',
      gap: spacing.sm,
      paddingHorizontal: spacing.md,
      paddingVertical: spacing.sm,
      backgroundColor: colors.surface,
      borderBottomWidth: StyleSheet.hairlineWidth,
      borderBottomColor: colors.border,
    },
    wrapEmbedded: {
      paddingHorizontal: 0,
      backgroundColor: 'transparent',
      borderBottomWidth: 0,
    },
    searchBox: {
      flex: 1,
      flexDirection: 'row',
      alignItems: 'center',
      backgroundColor: colors.background,
      borderRadius: radius.sm,
      borderWidth: 1,
      borderColor: colors.border,
      paddingHorizontal: spacing.sm,
      minHeight: 44,
    },
    searchIcon: {
      marginRight: spacing.xs,
    },
    input: {
      flex: 1,
      color: colors.text,
      fontSize: typography.body,
      paddingVertical: spacing.sm,
    },
    clearBtn: {
      padding: spacing.xs,
    },
    searchBtn: {
      width: 44,
      minHeight: 44,
      borderRadius: radius.sm,
      backgroundColor: colors.primary,
      alignItems: 'center',
      justifyContent: 'center',
    },
    searchBtnDisabled: {
      opacity: 0.45,
    },
    searchBtnPressed: {
      backgroundColor: colors.primaryDark,
    },
  });
}
