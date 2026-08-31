import { RouteProp, useNavigation, useRoute } from '@react-navigation/native';
import type { NativeStackNavigationProp } from '@react-navigation/native-stack';
import { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import {
  ActivityIndicator,
  FlatList,
  RefreshControl,
  StyleSheet,
  Text,
  View,
} from 'react-native';
import { SafeAreaView } from 'react-native-safe-area-context';
import { EmptyState } from '../components/EmptyState';
import { ErrorState } from '../components/ErrorState';
import { NlSearchBar } from '../components/NlSearchBar';
import { NlTagBar } from '../components/NlTagBar';
import { PriceStatsBar } from '../components/PriceStatsBar';
import { ProductCard } from '../components/ProductCard';
import { CaptureFlowHeaderRight } from '../components/CaptureFlowHomeButton';
import { ScreenHeader } from '../components/ScreenHeader';
import { SkeletonListRow } from '../components/Skeleton';
import { SortChips } from '../components/SortChips';
import { useToast } from '../components/Toast';
import type { AppTheme } from '../contexts/ThemeContext';
import { useTheme } from '../contexts/ThemeContext';
import { spacing, typography } from '../constants/theme';
import { useThemedStyles } from '../hooks/useThemedStyles';
import type { RootStackParamList } from '../navigation/types';
import { getErrorMessage } from '../services/api';
import { parseNaturalLanguage, syncNlSession } from '../services/llmFilter';
import { fetchProducts } from '../services/products';
import type { NlSearchTag, ProductFilters } from '../types/filter';
import { mergeTagsFromResponse, rebuildStateFromTags, removeTag } from '../utils/nlTags';
import type {
  ProductItem,
  ProductListStats,
  SortOrder,
  SortType,
} from '../types/product';

type Nav = NativeStackNavigationProp<RootStackParamList>;
type Route = RouteProp<RootStackParamList, 'ProductList'>;

const PAGE_SIZE = 10;

export function ProductListScreen() {
  const { colors } = useTheme();
  const styles = useThemedStyles(createStyles);
  const navigation = useNavigation<Nav>();
  const route = useRoute<Route>();
  const {
    taskId,
    cardAction,
    attributes,
    initialSort,
    filters: initialFilters,
    platform,
    platformLabel,
    platforms: routePlatforms,
    platformLabels,
  } = route.params;
  const activePlatforms = useMemo(
    () => (routePlatforms?.length ? routePlatforms : platform ? [platform] : undefined),
    [routePlatforms, platform],
  );
  const activeLabels = useMemo(
    () => (platformLabels?.length ? platformLabels : platformLabel ? [platformLabel] : undefined),
    [platformLabels, platformLabel],
  );
  const { showToast } = useToast();

  const [items, setItems] = useState<ProductItem[]>([]);
  const [stats, setStats] = useState<ProductListStats | null>(null);
  const [total, setTotal] = useState(0);
  const [sort, setSort] = useState<SortType>(initialSort ?? 'recommend');
  const [sortOrder, setSortOrder] = useState<SortOrder>('desc');
  const [filters, setFilters] = useState<ProductFilters | undefined>(initialFilters);
  const [nlTags, setNlTags] = useState<NlSearchTag[]>([]);
  const [supplementJson, setSupplementJson] = useState<Record<string, unknown>>({});
  const [triggerRecall, setTriggerRecall] = useState(false);
  const [page, setPage] = useState(1);
  const [hasMore, setHasMore] = useState(false);
  const [loading, setLoading] = useState(true);
  const [refreshing, setRefreshing] = useState(false);
  const [loadingMore, setLoadingMore] = useState(false);
  const [nlLoading, setNlLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const requestSeqRef = useRef(0);

  const loadPage = useCallback(
    async (
      pageNum: number,
      append: boolean,
      overrides?: Partial<{
        sort: SortType;
        sortOrder: SortOrder;
        filters: ProductFilters | undefined;
      }>,
    ) => {
      const seq = ++requestSeqRef.current;
      if (pageNum === 1) setLoading(true);
      else setLoadingMore(true);
      setError(null);
      const nextSort = overrides?.sort ?? sort;
      const nextSortOrder = overrides?.sortOrder ?? sortOrder;
      const nextFilters = overrides?.filters ?? filters;
      try {
        const res = await fetchProducts({
          taskId,
          page: pageNum,
          pageSize: PAGE_SIZE,
          sort: nextSort,
          sortOrder: nextSortOrder,
          filters: nextFilters,
          cardAction,
          attributes,
          platform: activePlatforms?.length === 1 ? activePlatforms[0] : undefined,
          platforms: activePlatforms,
          supplementJson,
          nlTags,
          triggerRecall,
        });
        // 防止并发/重复请求互相覆盖：只应用最后一次请求的结果
        if (seq !== requestSeqRef.current) return;
        setStats(res.stats);
        setTotal(res.total);
        setHasMore(res.hasMore);
        setPage(pageNum);
        setItems((prev) => (append ? [...prev, ...res.items] : res.items));
      } catch (err) {
        if (seq !== requestSeqRef.current) return;
        setError(getErrorMessage(err));
        if (!append) setItems([]);
      } finally {
        if (seq !== requestSeqRef.current) return;
        setLoading(false);
        setRefreshing(false);
        setLoadingMore(false);
      }
    },
    [
      taskId,
      sort,
      sortOrder,
      filters,
      cardAction,
      attributes,
      activePlatforms,
      supplementJson,
      nlTags,
      triggerRecall,
    ],
  );

  // 当查询条件变化时自动 reload（第 1 页），保证切换排序/过滤都会刷新列表。
  useEffect(() => {
    loadPage(1, false);
  }, [
    loadPage,
    taskId,
    sort,
    sortOrder,
    filters,
    cardAction,
    attributes,
    activePlatforms,
    supplementJson,
    nlTags,
    triggerRecall,
  ]);

  const onRefresh = () => {
    setRefreshing(true);
    loadPage(1, false);
  };

  const onLoadMore = () => {
    if (!hasMore || loadingMore || loading) return;
    loadPage(page + 1, true);
  };

  const mapNlSort = (sortBy?: string): SortType | undefined => {
    if (!sortBy) return undefined;
    if (sortBy === 'good_rate') return 'rating';
    if (
      sortBy === 'recommend' ||
      sortBy === 'price_asc' ||
      sortBy === 'sales' ||
      sortBy === 'rating' ||
      sortBy === 'near_history_low'
    ) {
      return sortBy as SortType;
    }
    if (sortBy === 'price_desc') return 'price_asc';
    return undefined;
  };

  const handleNlSearch = async (query: string) => {
    setNlLoading(true);
    try {
      const res = await parseNaturalLanguage(query, taskId, {
        existingTags: nlTags,
        existingSupplement: supplementJson,
      });
      const nextTags = mergeTagsFromResponse(nlTags, res.tags, res.tag);
      const rebuilt = rebuildStateFromTags(nextTags);
      const nextFilters = rebuilt.filters;
      const nextSupplement = res.supplementJson ?? rebuilt.supplementJson;
      const nextTrigger = res.triggerRecall ?? rebuilt.triggerRecall;
      const nextSort = mapNlSort(res.sortBy) ?? sort;
      const nextSortOrder: SortOrder =
        res.sortBy === 'price_asc'
          ? 'asc'
          : res.sortBy === 'price_desc'
            ? 'desc'
            : sortOrder;

      setNlTags(nextTags);
      setSupplementJson(nextSupplement);
      setTriggerRecall(nextTrigger);
      setFilters(nextFilters);
      setSort(nextSort);
      setSortOrder(nextSortOrder);

      const msg =
        res.interpretation ?? res.explanation ?? '已更新列表';
      showToast(msg, 'success');
    } catch (err) {
      showToast(getErrorMessage(err), 'error');
    } finally {
      setNlLoading(false);
    }
  };

  const handleRemoveTag = (tagId: string) => {
    const nextTags = removeTag(nlTags, tagId);
    const rebuilt = rebuildStateFromTags(nextTags);
    setNlTags(nextTags);
    setFilters(rebuilt.filters);
    setSupplementJson(rebuilt.supplementJson);
    setTriggerRecall(rebuilt.triggerRecall);
    void syncNlSession(taskId, nextTags, rebuilt.supplementJson);
  };

  const headerTitle = activeLabels?.length
    ? activeLabels.length === 1
      ? `${activeLabels[0]} 商品`
      : `${activeLabels.join(' · ')} 比价`
    : '比价列表';
  const resultSubtitle =
    total > 0
      ? activeLabels?.length
        ? activeLabels.length === 1
          ? `${activeLabels[0]} 内 ${total} 件商品`
          : `${activeLabels.length} 个平台 · ${total} 件商品`
        : `共 ${total} 件比价结果`
      : loading
        ? '加载中…'
        : undefined;

  if (error && items.length === 0 && !loading) {
    return (
      <SafeAreaView style={styles.safe}>
        <ScreenHeader
          title={headerTitle}
          onBack={() => navigation.goBack()}
          rightAction={<CaptureFlowHeaderRight />}
        />
        <ErrorState message={error} onRetry={() => loadPage(1, false)} onBack={() => navigation.goBack()} />
      </SafeAreaView>
    );
  }

  const listHeader = (
    <View style={styles.listHeader}>
      <NlSearchBar loading={nlLoading} onSearch={handleNlSearch} />
      <NlTagBar tags={nlTags} onRemove={handleRemoveTag} />
      {stats && (
        <PriceStatsBar
          stats={stats}
          scopedToPlatform={Boolean(activePlatforms?.length)}
        />
      )}
      <SortChips
        value={sort}
        sortOrder={sortOrder}
        onChange={setSort}
        onSortOrderChange={setSortOrder}
        resultCount={total}
      />
      {loading && items.length === 0 && (
        <View style={styles.skeletonBlock}>
          <SkeletonListRow />
          <SkeletonListRow />
          <SkeletonListRow />
          <SkeletonListRow />
        </View>
      )}
      {!loading && items.length > 0 && (
        <View style={styles.sectionLabel}>
          <Text style={styles.sectionLabelText}>比价结果</Text>
        </View>
      )}
    </View>
  );

  return (
    <SafeAreaView style={styles.safe} edges={['left', 'right', 'bottom']}>
      <ScreenHeader
        title={headerTitle}
        subtitle={resultSubtitle}
        onBack={() => navigation.goBack()}
        rightAction={<CaptureFlowHeaderRight />}
      />
      <FlatList
        data={items}
        keyExtractor={(item) => item.id}
        renderItem={({ item, index }) => (
          <ProductCard
            item={item}
            variant="list"
            showDivider={index < items.length - 1}
            onPress={() =>
              navigation.navigate('ProductDetail', { item, taskId })
            }
          />
        )}
        removeClippedSubviews
        initialNumToRender={8}
        maxToRenderPerBatch={10}
        windowSize={7}
        style={styles.list}
        contentContainerStyle={styles.listContent}
        ListHeaderComponent={listHeader}
        ListEmptyComponent={
          !loading ? (
            <View style={styles.emptyWrap}>
              <EmptyState
                title="暂无商品"
                message="未找到符合条件的比价结果，请调整筛选或排序"
                actionLabel="重新加载"
                onAction={() => loadPage(1, false)}
              />
            </View>
          ) : null
        }
        ListFooterComponent={
          <View>
            {loadingMore && (
              <ActivityIndicator color={colors.primary} style={styles.footer} />
            )}
            {!loading && !loadingMore && items.length > 0 && !hasMore && (
              <Text style={styles.endHint}>— 已展示全部结果 —</Text>
            )}
          </View>
        }
        refreshControl={
          <RefreshControl
            refreshing={refreshing}
            onRefresh={onRefresh}
            tintColor={colors.primary}
          />
        }
        onEndReached={onLoadMore}
        onEndReachedThreshold={0.3}
      />
    </SafeAreaView>
  );
}

function createStyles(theme: AppTheme) {
  const { colors } = theme;
  return StyleSheet.create({
  safe: {
    flex: 1,
    backgroundColor: colors.background,
  },
  list: {
    flex: 1,
    backgroundColor: colors.surface,
  },
  listContent: {
    paddingBottom: spacing.xxl,
    flexGrow: 1,
  },
  listHeader: {
    backgroundColor: colors.background,
  },
  skeletonBlock: {
    backgroundColor: colors.surface,
  },
  sectionLabel: {
    backgroundColor: colors.surface,
    paddingHorizontal: spacing.md,
    paddingTop: spacing.sm,
    paddingBottom: spacing.xs,
    borderBottomWidth: StyleSheet.hairlineWidth,
    borderBottomColor: colors.border,
  },
  sectionLabelText: {
    fontSize: typography.small,
    fontWeight: '700',
    color: colors.textMuted,
    textTransform: 'uppercase',
    letterSpacing: 0.5,
  },
  emptyWrap: {
    backgroundColor: colors.background,
    padding: spacing.lg,
  },
  footer: {
    paddingVertical: spacing.lg,
    backgroundColor: colors.surface,
  },
  endHint: {
    textAlign: 'center',
    fontSize: typography.small,
    color: colors.textMuted,
    paddingVertical: spacing.lg,
    backgroundColor: colors.surface,
  },
  });
}
