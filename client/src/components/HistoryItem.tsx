import { Pressable, StyleSheet, Text, View } from 'react-native';
import type { AppTheme } from '../contexts/ThemeContext';
import { radius, spacing, typography } from '../constants/theme';
import { useThemedStyles } from '../hooks/useThemedStyles';
import { pickHistoryImageUri } from '../utils/recognitionImage';
import { AppImage } from './AppImage';
import type { HistoryRecord } from '../types/history';

interface HistoryItemProps {
  record: HistoryRecord;
  onPress: () => void;
  variant?: 'card' | 'list';
  showDivider?: boolean;
}

function formatTime(ts: number): string {
  const d = new Date(ts);
  return `${d.getMonth() + 1}/${d.getDate()} ${d.getHours()}:${String(d.getMinutes()).padStart(2, '0')}`;
}

export function HistoryItem({
  record,
  onPress,
  variant = 'card',
  showDivider = true,
}: HistoryItemProps) {
  const styles = useThemedStyles(createStyles);
  const isList = variant === 'list';
  const thumbUri = pickHistoryImageUri(record.recognition, record.imageUri);

  return (
    <Pressable
      onPress={onPress}
      style={({ pressed }) => [
        isList ? styles.listRow : styles.cardRow,
        pressed && styles.pressed,
        isList && showDivider && styles.listDivider,
      ]}
    >
      <AppImage uri={thumbUri} style={isList ? styles.thumbList : styles.thumbCard} />
      <View style={styles.body}>
        <Text style={styles.summary} numberOfLines={1}>
          {record.summary}
        </Text>
        <Text style={styles.meta}>
          {record.attributes.categoryL2} · {formatTime(record.createdAt)}
        </Text>
      </View>
      <Text style={styles.arrow}>›</Text>
    </Pressable>
  );
}

function createStyles(theme: AppTheme) {
  const { colors } = theme;
  return StyleSheet.create({
    pressed: {
      opacity: 0.9,
    },
    cardRow: {
      flexDirection: 'row',
      alignItems: 'center',
      backgroundColor: colors.surface,
      borderRadius: radius.md,
      padding: spacing.md,
      marginBottom: spacing.md,
      borderWidth: 1,
      borderColor: colors.border,
    },
    listRow: {
      flexDirection: 'row',
      alignItems: 'center',
      backgroundColor: colors.surface,
      padding: spacing.md,
    },
    listDivider: {
      borderBottomWidth: StyleSheet.hairlineWidth,
      borderBottomColor: colors.border,
    },
    thumbCard: {
      width: 56,
      height: 56,
      borderRadius: radius.sm,
      backgroundColor: colors.surfaceLight,
    },
    thumbList: {
      width: 52,
      height: 52,
      borderRadius: radius.sm,
      backgroundColor: colors.surfaceLight,
    },
    body: {
      flex: 1,
      marginLeft: spacing.md,
    },
    summary: {
      fontSize: typography.body,
      fontWeight: '600',
      color: colors.text,
    },
    meta: {
      fontSize: typography.small,
      color: colors.textMuted,
      marginTop: spacing.xs,
    },
    arrow: {
      fontSize: 22,
      color: colors.textMuted,
      marginLeft: spacing.sm,
    },
  });
}
