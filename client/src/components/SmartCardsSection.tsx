import { useCallback, useEffect, useState } from 'react';
import { ScrollView, StyleSheet, Text, View } from 'react-native';
import { fetchSmartCards } from '../services/smartCards';
import type { AppTheme } from '../contexts/ThemeContext';
import { spacing, typography } from '../constants/theme';
import { useThemedStyles } from '../hooks/useThemedStyles';
import type { ProductAttributes } from '../types/recognize';
import type { SmartCard, SmartCardAction } from '../types/smartCard';
import { Skeleton } from './Skeleton';
import { SmartCardItem } from './SmartCardItem';

interface SmartCardsSectionProps {
  taskId: string;
  attributes?: ProductAttributes;
  /** BFF 聚合结果已含卡片时传入，跳过网络请求 */
  initialCards?: SmartCard[];
  refreshKey?: number;
  onCardPress: (action: SmartCardAction) => void;
  /** grid：淘宝宫格；scroll：横向滑动卡片 */
  layout?: 'grid' | 'scroll';
  title?: string;
}

export function SmartCardsSection({
  taskId,
  attributes,
  initialCards,
  refreshKey = 0,
  onCardPress,
  layout = 'scroll',
  title = '购物建议',
}: SmartCardsSectionProps) {
  const styles = useThemedStyles(createStyles);
  const [cards, setCards] = useState<SmartCard[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const isGrid = layout === 'grid';

  const load = useCallback(async () => {
    if (initialCards && initialCards.length > 0) {
      setCards(initialCards);
      setLoading(false);
      setError(null);
      return;
    }
    setLoading(true);
    setError(null);
    try {
      const data = await fetchSmartCards(taskId, attributes);
      setCards(data);
    } catch {
      setError('智能建议加载失败');
      setCards([]);
    } finally {
      setLoading(false);
    }
  }, [taskId, attributes, initialCards, refreshKey]);

  useEffect(() => {
    load();
  }, [load]);

  return (
    <View style={[styles.section, isGrid && styles.sectionGrid]}>
      <View style={styles.headRow}>
        <Text style={styles.headTitle}>{title}</Text>
        {!loading && cards.length > 0 && (
          <Text style={styles.headHint}>{cards.length} 个入口</Text>
        )}
      </View>

      {loading && isGrid && (
        <View style={styles.gridSkeleton}>
          {[1, 2, 3, 4, 5, 6].map((i) => (
            <Skeleton
              key={i}
              width="30%"
              height={72}
              borderRadius={8}
              style={styles.gridSkeletonItem}
            />
          ))}
        </View>
      )}

      {loading && !isGrid && (
        <ScrollView horizontal showsHorizontalScrollIndicator={false}>
          {[1, 2, 3].map((i) => (
            <Skeleton
              key={i}
              width={148}
              height={100}
              borderRadius={8}
              style={{ marginRight: spacing.sm }}
            />
          ))}
        </ScrollView>
      )}

      {!loading && error && <Text style={styles.errorText}>{error}</Text>}

      {!loading && !error && cards.length === 0 && (
        <Text style={styles.emptyText}>暂无推荐操作</Text>
      )}

      {!loading && cards.length > 0 && isGrid && (
        <View style={styles.grid}>
          {cards.map((card) => (
            <SmartCardItem
              key={card.id}
              card={card}
              layout="grid"
              onPress={() => onCardPress(card.action)}
            />
          ))}
        </View>
      )}

      {!loading && cards.length > 0 && !isGrid && (
        <ScrollView
          horizontal
          showsHorizontalScrollIndicator={false}
          contentContainerStyle={styles.scroll}
        >
          {cards.map((card) => (
            <SmartCardItem
              key={card.id}
              card={card}
              onPress={() => onCardPress(card.action)}
            />
          ))}
        </ScrollView>
      )}
    </View>
  );
}

function createStyles(theme: AppTheme) {
  const { colors } = theme;
  return StyleSheet.create({
  section: {
    marginTop: spacing.lg,
  },
  sectionGrid: {
    marginTop: 0,
    backgroundColor: colors.surface,
    paddingTop: spacing.md,
    paddingBottom: spacing.sm,
    marginBottom: spacing.sm,
  },
  headRow: {
    flexDirection: 'row',
    alignItems: 'center',
    justifyContent: 'space-between',
    paddingHorizontal: spacing.md,
    marginBottom: spacing.sm,
  },
  headTitle: {
    fontSize: typography.body,
    fontWeight: '700',
    color: colors.text,
  },
  headHint: {
    fontSize: typography.small,
    color: colors.textMuted,
  },
  grid: {
    flexDirection: 'row',
    flexWrap: 'wrap',
    justifyContent: 'space-between',
    paddingHorizontal: spacing.md,
  },
  gridSkeleton: {
    flexDirection: 'row',
    flexWrap: 'wrap',
    justifyContent: 'space-between',
    paddingHorizontal: spacing.md,
    gap: spacing.sm,
  },
  gridSkeletonItem: {
    marginBottom: spacing.sm,
  },
  scroll: {
    paddingHorizontal: spacing.md,
    paddingRight: spacing.lg,
  },
  emptyText: {
    color: colors.textMuted,
    fontSize: typography.body,
    paddingVertical: spacing.lg,
    paddingHorizontal: spacing.md,
  },
  errorText: {
    color: colors.error,
    fontSize: typography.caption,
    paddingHorizontal: spacing.md,
    paddingBottom: spacing.md,
  },
  });
}
