import { useCallback, useEffect, useState } from 'react';
import {
  Pressable,
  ScrollView,
  StyleSheet,
  Text,
  View,
} from 'react-native';
import { AppImage } from './AppImage';
import { SectionHeader } from './SectionHeader';
import { Skeleton } from './Skeleton';
import type { AppTheme } from '../contexts/ThemeContext';
import { useTheme } from '../contexts/ThemeContext';
import { resolveProductPlatformLabel } from '../constants/platforms';
import { radius, spacing, typography } from '../constants/theme';
import { useThemedStyles } from '../hooks/useThemedStyles';
import { HOME_RECOMMEND_TASK_ID } from '../mocks/personalizedRecommend';
import { fetchPersonalizedRank } from '../services/personalizedRecommend';
import type { PersonalizedRankItem } from '../types/recommendation';
import type { ProductItem } from '../types/product';
import { getProductImages } from '../utils/productImages';

const CARD_WIDTH = 120;

interface PersonalizedRankSectionProps {
  onItemPress: (item: ProductItem) => void;
  refreshKey?: number;
}

export function PersonalizedRankSection({
  onItemPress,
  refreshKey = 0,
}: PersonalizedRankSectionProps) {
  const styles = useThemedStyles(createStyles);
  const [items, setItems] = useState<PersonalizedRankItem[]>([]);
  const [title, setTitle] = useState('推荐榜单');
  const [subtitle, setSubtitle] = useState<string>();
  const [loading, setLoading] = useState(true);

  const load = useCallback(async () => {
    setLoading(true);
    try {
      const res = await fetchPersonalizedRank();
      setItems(res.items);
      setTitle(res.title);
      setSubtitle(res.subtitle);
    } catch {
      setItems([]);
      setSubtitle(undefined);
    } finally {
      setLoading(false);
    }
  }, [refreshKey]);

  useEffect(() => {
    load();
  }, [load]);

  return (
    <View style={styles.section}>
      <SectionHeader
        title={title}
        subtitle={subtitle}
        style={styles.header}
      />

      {loading && (
        <ScrollView horizontal showsHorizontalScrollIndicator={false}>
          {[1, 2, 3, 4].map((i) => (
            <Skeleton
              key={i}
              width={CARD_WIDTH}
              height={168}
              borderRadius={radius.md}
              style={i < 4 ? styles.cardGap : undefined}
            />
          ))}
        </ScrollView>
      )}

      {!loading && items.length === 0 && (
        <Text style={styles.empty}>拍照识物后将为你生成推荐</Text>
      )}

      {!loading && items.length > 0 && (
        <ScrollView
          horizontal
          showsHorizontalScrollIndicator={false}
          contentContainerStyle={styles.scroll}
        >
          {items.map((row) => (
            <RankCard
              key={row.item.id}
              row={row}
              onPress={() => onItemPress(row.item)}
            />
          ))}
        </ScrollView>
      )}
    </View>
  );
}

function RankCard({
  row,
  onPress,
}: {
  row: PersonalizedRankItem;
  onPress: () => void;
}) {
  const { colors, rankColors } = useTheme();
  const styles = useThemedStyles(createStyles);
  const rankColorMap: Record<number, string> = {
    1: rankColors.gold,
    2: rankColors.silver,
    3: rankColors.bronze,
  };
  const rankColor = rankColorMap[row.rank] ?? colors.textMuted;

  return (
    <Pressable
      onPress={onPress}
      style={({ pressed }) => [styles.card, pressed && styles.pressed]}
    >
      <View style={[styles.rank, { backgroundColor: rankColor }]}>
        <Text style={styles.rankText}>{row.rank}</Text>
      </View>
      <AppImage uri={getProductImages(row.item)[0]} style={styles.image} />
      <Text style={styles.title} numberOfLines={2}>
        {row.item.title}
      </Text>
      <Text style={styles.price}>¥{formatPrice(row.item.price)}</Text>
      <Text style={styles.platform} numberOfLines={1}>
        {resolveProductPlatformLabel(row.item)}
      </Text>
    </Pressable>
  );
}

function formatPrice(price: number): string {
  return Number.isInteger(price) ? String(price) : price.toFixed(2);
}

export { HOME_RECOMMEND_TASK_ID };

function createStyles(theme: AppTheme) {
  const { colors } = theme;
  return StyleSheet.create({
  section: {
    marginBottom: spacing.lg,
  },
  header: {
    marginBottom: spacing.sm,
  },
  scroll: {
    gap: spacing.sm,
    paddingRight: spacing.md,
  },
  cardGap: {
    marginRight: spacing.sm,
  },
  empty: {
    fontSize: typography.caption,
    color: colors.textMuted,
    paddingVertical: spacing.md,
  },
  card: {
    width: CARD_WIDTH,
    backgroundColor: colors.surface,
    borderRadius: radius.md,
    borderWidth: 1,
    borderColor: colors.border,
    padding: spacing.sm,
    overflow: 'hidden',
  },
  rank: {
    position: 'absolute',
    top: spacing.sm,
    left: spacing.sm,
    zIndex: 1,
    minWidth: 20,
    height: 20,
    borderRadius: 10,
    alignItems: 'center',
    justifyContent: 'center',
    paddingHorizontal: 5,
  },
  rankText: {
    fontSize: 11,
    fontWeight: '800',
    color: colors.background,
  },
  image: {
    width: '100%',
    height: 88,
    borderRadius: radius.sm,
    backgroundColor: colors.surfaceLight,
    marginBottom: spacing.sm,
  },
  title: {
    fontSize: typography.small,
    color: colors.text,
    lineHeight: 16,
    minHeight: 32,
    marginBottom: 4,
  },
  price: {
    fontSize: typography.body,
    fontWeight: '700',
    color: colors.text,
    marginBottom: 2,
  },
  platform: {
    fontSize: 10,
    color: colors.textMuted,
  },
  pressed: {
    opacity: 0.9,
  },
  });
}
