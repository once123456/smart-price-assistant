import { Ionicons } from '@expo/vector-icons';
import { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import {
  Animated,
  Dimensions,
  FlatList,
  PanResponder,
  ScrollView,
  StyleSheet,
  Text,
  View,
  type ListRenderItemInfo,
  type NativeScrollEvent,
  type NativeSyntheticEvent,
} from 'react-native';
import type { AppTheme } from '../contexts/ThemeContext';
import { useTheme } from '../contexts/ThemeContext';
import { getPlatformTheme } from '../constants/platforms';
import { radius, spacing, typography } from '../constants/theme';
import { useThemedStyles } from '../hooks/useThemedStyles';
import { PlatformDiscountSection } from './PlatformPromotionDetail';
import type {
  BestOfferSummary,
  PlatformAiDecision,
  PlatformOffer,
  PlatformSummary,
} from '../types/platformSummary';
import { cleanAiTextLine, coerceAiTextLines } from '../utils/aiTextLines';

const { width: SCREEN_WIDTH, height: SCREEN_HEIGHT } = Dimensions.get('window');
export const PLATFORM_PAGE_WIDTH = SCREEN_WIDTH;
export const PLATFORM_CARD_WIDTH = SCREEN_WIDTH - spacing.lg * 2;
/** 加载占位用；实际卡片高度由轮播区域 onLayout 动态计算 */
export const PLATFORM_CARD_HEIGHT = Math.min(560, SCREEN_HEIGHT * 0.62);

const SWIPE_TRIGGER_DISTANCE = 36;
const SWIPE_ZONE_MIN_HEIGHT = 56;

interface PlatformCarouselProps {
  platforms: PlatformSummary[];
  platformOffers?: PlatformOffer[];
  taskId?: string;
  selectedPlatformKeys: string[];
  aiDecision?: PlatformAiDecision | null;
  bestOfferSummary?: BestOfferSummary | null;
  onActiveChange: (index: number) => void;
  onSwipeUpSelect: (index: number) => void;
  onSwipeDownDeselect: (index: number) => void;
  onPromotionPreferenceChange?: () => void | Promise<void>;
}

function buildPlatformAiAdvice(
  summary: PlatformSummary,
  aiDecision: PlatformAiDecision | null | undefined,
): { main: string; extras: string[] } {
  if (!aiDecision) {
    return { main: summary.recommendReason, extras: [] };
  }

  const whyLines = coerceAiTextLines(aiDecision.why, 5);
  const warningLines = coerceAiTextLines(aiDecision.warnings, 3);
  const main =
    cleanAiTextLine(aiDecision.summary) || summary.recommendReason;

  const isRecommended = aiDecision.recommended_platform === summary.platformKey;
  const extras: string[] = [];

  if (isRecommended) {
    extras.push(...whyLines.slice(0, 2));
    const warnings = warningLines.filter(
      (w) =>
        w.includes(summary.platformLabel) ||
        w.toLowerCase().includes(summary.platformKey.toLowerCase()),
    );
    extras.push(...warnings);
    return { main, extras };
  }

  const warning = warningLines.find((w) =>
    w.includes(summary.platformLabel),
  );
  if (warning) {
    extras.push(warning);
  }
  return { main: summary.recommendReason, extras };
}

function SwipeActionBar({
  theme,
  styles,
  liftAnim,
  onAdd,
  onRemove,
  onGestureActiveChange,
  isInCandidate,
}: {
  theme: ReturnType<typeof getPlatformTheme>;
  styles: ReturnType<typeof createCardStyles>;
  liftAnim: Animated.Value;
  onAdd: () => void;
  onRemove: () => void;
  onGestureActiveChange: (active: boolean) => void;
  isInCandidate: boolean;
}) {
  const onAddRef = useRef(onAdd);
  const onRemoveRef = useRef(onRemove);
  const onGestureActiveChangeRef = useRef(onGestureActiveChange);
  const isInCandidateRef = useRef(isInCandidate);
  onAddRef.current = onAdd;
  onRemoveRef.current = onRemove;
  onGestureActiveChangeRef.current = onGestureActiveChange;
  isInCandidateRef.current = isInCandidate;

  const resetLift = useCallback(() => {
    Animated.spring(liftAnim, { toValue: 0, useNativeDriver: true, friction: 7 }).start();
  }, [liftAnim]);

  const triggerAdd = useCallback(() => {
    if (isInCandidateRef.current) return;
    onAddRef.current();
    resetLift();
  }, [resetLift]);

  const triggerRemove = useCallback(() => {
    if (!isInCandidateRef.current) return;
    onRemoveRef.current();
    resetLift();
  }, [resetLift]);

  const swipePan = useRef(
    PanResponder.create({
      onStartShouldSetPanResponder: () => true,
      onMoveShouldSetPanResponder: (_, g) => {
        const inCandidate = isInCandidateRef.current;
        if (inCandidate) {
          return g.dy > 6 || (Math.abs(g.dy) <= 6 && Math.abs(g.dx) <= 6);
        }
        return g.dy < -6 || (Math.abs(g.dy) <= 6 && Math.abs(g.dx) <= 6);
      },
      onPanResponderTerminationRequest: () => false,
      onPanResponderGrant: () => {
        onGestureActiveChangeRef.current(true);
      },
      onPanResponderMove: (_, g) => {
        if (isInCandidateRef.current) {
          if (g.dy <= 0) return;
          liftAnim.setValue(Math.max(0, g.dy * 0.45));
          return;
        }
        if (g.dy >= 0) return;
        liftAnim.setValue(Math.min(0, g.dy * 0.45));
      },
      onPanResponderRelease: (_, g) => {
        onGestureActiveChangeRef.current(false);
        resetLift();
        if (isInCandidateRef.current) {
          const isSwipeDown =
            g.dy > SWIPE_TRIGGER_DISTANCE ||
            (g.vy != null && g.vy > 0.45);
          if (isSwipeDown) {
            triggerRemove();
          }
          return;
        }
        const isSwipeUp =
          g.dy < -SWIPE_TRIGGER_DISTANCE ||
          (g.vy != null && g.vy < -0.45);
        const isTap = Math.abs(g.dy) < 12 && Math.abs(g.dx) < 12;
        if (isSwipeUp || isTap) {
          triggerAdd();
        }
      },
      onPanResponderTerminate: () => {
        onGestureActiveChangeRef.current(false);
        resetLift();
      },
    }),
  ).current;

  return (
    <View
      style={styles.swipeZone}
      {...swipePan.panHandlers}
      accessibilityRole="button"
      accessibilityLabel={
        isInCandidate ? '下滑移出候选平台' : '点击或上滑加入候选平台'
      }
    >
      <View
        style={[styles.swipeBar, isInCandidate && styles.swipeBarDone]}
        pointerEvents="none"
      >
        {isInCandidate ? (
          <>
            <Ionicons name="checkmark-circle" size={18} color={theme.accent} />
            <Ionicons name="arrow-down" size={18} color={theme.accent} />
            <Text style={[styles.swipeBarText, { color: theme.accent }]}>下滑移出候选</Text>
          </>
        ) : (
          <>
            <Ionicons name="arrow-up" size={18} color={theme.accent} />
            <Text style={[styles.swipeBarText, { color: theme.accent }]}>点击或上滑加入</Text>
          </>
        )}
      </View>
    </View>
  );
}

function buildLoopedData(platforms: PlatformSummary[]): PlatformSummary[] {
  if (platforms.length <= 1) return platforms;
  return [...platforms, ...platforms, ...platforms];
}

function Metric({
  label,
  value,
  highlight,
  styles,
}: {
  label: string;
  value: string;
  highlight?: boolean;
  styles: ReturnType<typeof createCardStyles>;
}) {
  const { colors } = useTheme();
  return (
    <View style={styles.metric}>
      <Text style={styles.metricLabel}>{label}</Text>
      <Text style={[styles.metricValue, highlight && { color: colors.price }]} numberOfLines={1}>
        {value}
      </Text>
    </View>
  );
}

function CarouselCard({
  summary,
  platformOffer,
  taskId,
  aiDecision,
  bestOfferSummary,
  cardHeight,
  isActive,
  isInCandidate,
  onSwipeUp,
  onSwipeDown,
  onGestureActiveChange,
  onPromotionPreferenceChange,
}: {
  summary: PlatformSummary;
  platformOffer?: PlatformOffer | null;
  taskId?: string;
  aiDecision?: PlatformAiDecision | null;
  bestOfferSummary?: BestOfferSummary | null;
  cardHeight: number;
  isActive: boolean;
  isInCandidate: boolean;
  onSwipeUp: () => void;
  onSwipeDown: () => void;
  onGestureActiveChange: (active: boolean) => void;
  onPromotionPreferenceChange?: () => void | Promise<void>;
}) {
  const { colors } = useTheme();
  const styles = useThemedStyles(createCardStyles);
  const theme = getPlatformTheme(summary.platformKey, colors.primary);
  const liftAnim = useRef(new Animated.Value(0)).current;
  const onGestureActiveChangeRef = useRef(onGestureActiveChange);
  onGestureActiveChangeRef.current = onGestureActiveChange;

  useEffect(() => {
    if (!isActive) {
      liftAnim.setValue(0);
      onGestureActiveChangeRef.current(false);
    }
  }, [isActive, liftAnim]);

  const aiAdvice = buildPlatformAiAdvice(summary, aiDecision);

  return (
    <Animated.View
      style={[
        styles.cardWrap,
        {
          height: cardHeight,
          transform: [{ translateY: liftAnim }, { scale: isActive ? 1 : 0.92 }],
          opacity: isActive ? 1 : 0.5,
        },
      ]}
    >
      <View
        style={[
          styles.card,
          { borderColor: isInCandidate ? theme.accent : colors.border },
        ]}
      >
        <ScrollView
          style={styles.scroll}
          contentContainerStyle={styles.scrollContent}
          showsVerticalScrollIndicator={false}
          scrollEnabled={isActive}
          nestedScrollEnabled
        >
          <View style={[styles.headerBar, { backgroundColor: theme.muted }]}>
            <View style={styles.headerLeft}>
              <Ionicons
                name={theme.icon as keyof typeof Ionicons.glyphMap}
                size={22}
                color={theme.accent}
              />
              <Text style={[styles.platformName, { color: theme.accent }]}>
                {summary.platformLabel}
              </Text>
            </View>
            {isInCandidate ? (
              <View style={[styles.rankBadge, { backgroundColor: theme.accent }]}>
                <Ionicons name="checkmark" size={14} color="#fff" />
              </View>
            ) : (
              <View style={[styles.rankBadge, { backgroundColor: theme.accent }]}>
                <Text style={styles.rankText}>#{summary.rank}</Text>
              </View>
            )}
          </View>

          <View
            style={[
              styles.aiBox,
              { backgroundColor: theme.muted, borderColor: `${theme.accent}55` },
            ]}
          >
            <View style={styles.aiHead}>
              <Ionicons name="sparkles" size={14} color={theme.accent} />
              <Text style={[styles.aiLabel, { color: theme.accent }]}>AI 建议</Text>
            </View>
            <Text style={styles.aiText}>{aiAdvice.main}</Text>
            {aiAdvice.extras.map((line, idx) => (
              <Text key={`${idx}-${line}`} style={styles.aiExtra}>
                {line}
              </Text>
            ))}
          </View>

          <View style={styles.section}>
            <Text style={styles.sectionTitle}>召回能力</Text>
            <View style={styles.metricsRow}>
              <Metric label="相关商品" value={`${summary.recallCount} 件`} styles={styles} />
              <Metric
                label="高置信匹配"
                value={`${summary.highConfidenceCount} 件`}
                styles={styles}
              />
            </View>
          </View>

          <View style={styles.section}>
            <Text style={styles.sectionTitle}>价格力</Text>
            <View style={styles.metricsRow}>
              <Metric label="最低价" value={`¥${summary.minPrice}`} highlight styles={styles} />
              <Metric label="均价" value={`¥${summary.avgPrice}`} styles={styles} />
              <Metric label="价格带" value={summary.priceBand} styles={styles} />
            </View>
          </View>

          <PlatformDiscountSection
            platform={summary}
            platformOffer={platformOffer}
            taskId={taskId}
            bestOfferSummary={bestOfferSummary}
            theme={theme}
            metricStyles={styles}
            priceHighlightColor={colors.price}
            onPromotionPreferenceChange={onPromotionPreferenceChange}
          />

          {summary.tags.length > 0 ? (
            <View style={styles.tagRow}>
              {summary.tags.map((tag) => (
                <View
                  key={tag}
                  style={[styles.tag, { backgroundColor: theme.muted, borderColor: theme.accent }]}
                >
                  <Text style={[styles.tagText, { color: theme.accent }]}>{tag}</Text>
                </View>
              ))}
            </View>
          ) : null}
        </ScrollView>

        {isActive ? (
          <SwipeActionBar
            theme={theme}
            styles={styles}
            liftAnim={liftAnim}
            onAdd={onSwipeUp}
            onRemove={onSwipeDown}
            onGestureActiveChange={onGestureActiveChange}
            isInCandidate={isInCandidate}
          />
        ) : null}
      </View>
    </Animated.View>
  );
}

export function PlatformCarousel({
  platforms,
  platformOffers,
  taskId,
  selectedPlatformKeys,
  aiDecision,
  bestOfferSummary,
  onActiveChange,
  onSwipeUpSelect,
  onSwipeDownDeselect,
  onPromotionPreferenceChange,
}: PlatformCarouselProps) {
  const styles = useThemedStyles(createStyles);
  const listRef = useRef<FlatList<PlatformSummary>>(null);
  const data = useMemo(() => buildLoopedData(platforms), [platforms]);
  const count = platforms.length;
  const [activeIndex, setActiveIndex] = useState(0);
  const [listHeight, setListHeight] = useState(0);
  const [horizontalScrollEnabled, setHorizontalScrollEnabled] = useState(true);
  const swipeGestureCountRef = useRef(0);

  const handleSwipeGestureActiveChange = useCallback((active: boolean) => {
    if (active) {
      swipeGestureCountRef.current += 1;
      setHorizontalScrollEnabled(false);
      return;
    }
    swipeGestureCountRef.current = Math.max(0, swipeGestureCountRef.current - 1);
    if (swipeGestureCountRef.current === 0) {
      setHorizontalScrollEnabled(true);
    }
  }, []);

  const cardHeight = useMemo(() => {
    if (listHeight <= 0) return PLATFORM_CARD_HEIGHT;
    return Math.max(320, listHeight - spacing.xs);
  }, [listHeight]);

  useEffect(() => {
    onActiveChange(activeIndex);
  }, [activeIndex, onActiveChange]);

  const normalizeLoop = useCallback(
    (offsetX: number) => {
      if (count <= 1) return;
      const index = Math.round(offsetX / PLATFORM_PAGE_WIDTH);
      const realIndex = ((index % count) + count) % count;
      const targetOffset = (count + realIndex) * PLATFORM_PAGE_WIDTH;
      if (index < count || index >= count * 2) {
        listRef.current?.scrollToOffset({ offset: targetOffset, animated: false });
      }
      setActiveIndex(realIndex);
    },
    [count],
  );

  useEffect(() => {
    if (count === 0) return;
    if (count === 1) {
      setActiveIndex(0);
      return;
    }
    requestAnimationFrame(() => {
      listRef.current?.scrollToOffset({
        offset: count * PLATFORM_PAGE_WIDTH,
        animated: false,
      });
      setActiveIndex(0);
    });
  }, [count]);

  const onScroll = (e: NativeSyntheticEvent<NativeScrollEvent>) => {
    if (count === 0) return;
    const index = Math.round(e.nativeEvent.contentOffset.x / PLATFORM_PAGE_WIDTH);
    const realIndex = count === 1 ? 0 : ((index % count) + count) % count;
    setActiveIndex((prev) => (prev === realIndex ? prev : realIndex));
  };

  const handleSwipeUp = useCallback(
    (realIndex: number) => onSwipeUpSelect(realIndex),
    [onSwipeUpSelect],
  );

  const handleSwipeDown = useCallback(
    (realIndex: number) => onSwipeDownDeselect(realIndex),
    [onSwipeDownDeselect],
  );

  const offerByPlatform = useMemo(() => {
    const map = new Map<string, PlatformOffer>();
    for (const offer of platformOffers ?? []) {
      map.set(offer.platform_key, offer);
    }
    return map;
  }, [platformOffers]);

  const renderItem = ({ item, index }: ListRenderItemInfo<PlatformSummary>) => {
    const realIndex = count <= 1 ? 0 : index % count;
    return (
      <View style={[styles.itemWrap, { width: PLATFORM_PAGE_WIDTH, height: listHeight || undefined }]}>
        <CarouselCard
          summary={item}
          platformOffer={offerByPlatform.get(item.platformKey)}
          taskId={taskId}
          aiDecision={aiDecision}
          bestOfferSummary={bestOfferSummary}
          cardHeight={cardHeight}
          isActive={realIndex === activeIndex}
          isInCandidate={selectedPlatformKeys.includes(item.platformKey)}
          onSwipeUp={() => handleSwipeUp(realIndex)}
          onSwipeDown={() => handleSwipeDown(realIndex)}
          onGestureActiveChange={handleSwipeGestureActiveChange}
          onPromotionPreferenceChange={onPromotionPreferenceChange}
        />
      </View>
    );
  };

  if (count === 0) return null;

  return (
    <View style={styles.root}>
      <View
        style={styles.listSlot}
        onLayout={(e) => {
          const h = e.nativeEvent.layout.height;
          if (h > 0) setListHeight(h);
        }}
      >
        <FlatList
          ref={listRef}
          data={data}
          horizontal
          style={styles.list}
          contentContainerStyle={[
            styles.listContent,
            listHeight > 0 && { minHeight: listHeight },
          ]}
          extraData={{
            activeIndex,
            selectedPlatformKeys,
            cardHeight,
            listHeight,
            horizontalScrollEnabled,
            aiDecision,
            bestOfferSummary,
          }}
        keyExtractor={(item, index) => `${item.platformKey}-${index}`}
        renderItem={renderItem}
        scrollEnabled={horizontalScrollEnabled}
        showsHorizontalScrollIndicator={false}
        pagingEnabled
        snapToInterval={PLATFORM_PAGE_WIDTH}
        decelerationRate="fast"
        disableIntervalMomentum
        scrollEventThrottle={16}
        onScroll={onScroll}
        onMomentumScrollEnd={(e) => normalizeLoop(e.nativeEvent.contentOffset.x)}
        onScrollEndDrag={(e) => normalizeLoop(e.nativeEvent.contentOffset.x)}
        getItemLayout={(_, index) => ({
          length: PLATFORM_PAGE_WIDTH,
          offset: PLATFORM_PAGE_WIDTH * index,
          index,
        })}
        />
      </View>

      {count > 1 ? (
        <View style={styles.dots}>
          {platforms.map((p, i) => (
            <View
              key={p.platformKey}
              style={[
                styles.dot,
                i === activeIndex && styles.dotActive,
                selectedPlatformKeys.includes(p.platformKey) && styles.dotSelected,
              ]}
            />
          ))}
        </View>
      ) : null}
    </View>
  );
}

function createStyles(theme: AppTheme) {
  const { colors } = theme;
  return StyleSheet.create({
    root: {
      flex: 1,
    },
    listSlot: {
      flex: 1,
    },
    list: {
      flex: 1,
    },
    listContent: {
      flexGrow: 1,
      alignItems: 'center',
    },
    itemWrap: {
      alignItems: 'center',
      justifyContent: 'center',
    },
    dots: {
      flexDirection: 'row',
      justifyContent: 'center',
      gap: 6,
      paddingBottom: spacing.sm,
    },
    dot: {
      width: 6,
      height: 6,
      borderRadius: 3,
      backgroundColor: colors.border,
    },
    dotActive: {
      width: 18,
      backgroundColor: colors.primary,
    },
    dotSelected: {
      borderWidth: 1,
      borderColor: colors.primary,
    },
  });
}

function createCardStyles(theme: AppTheme) {
  const { colors } = theme;
  return StyleSheet.create({
    cardWrap: {
      width: PLATFORM_CARD_WIDTH,
    },
    card: {
      flex: 1,
      backgroundColor: colors.surface,
      borderRadius: radius.lg,
      borderWidth: 1.5,
      overflow: 'hidden',
    },
    scroll: {
      flex: 1,
    },
    scrollContent: {
      padding: spacing.md,
      paddingBottom: spacing.sm,
    },
    headerBar: {
      flexDirection: 'row',
      alignItems: 'center',
      justifyContent: 'space-between',
      borderRadius: radius.md,
      padding: spacing.sm,
      marginBottom: spacing.sm,
    },
    headerLeft: {
      flexDirection: 'row',
      alignItems: 'center',
      gap: spacing.sm,
      flex: 1,
    },
    platformName: {
      fontSize: typography.subtitle,
      fontWeight: '800',
    },
    rankBadge: {
      minWidth: 32,
      height: 28,
      paddingHorizontal: spacing.sm,
      borderRadius: radius.full,
      alignItems: 'center',
      justifyContent: 'center',
    },
    rankText: {
      color: '#fff',
      fontSize: typography.small,
      fontWeight: '700',
    },
    aiBox: {
      borderRadius: radius.md,
      borderWidth: 1,
      padding: spacing.sm,
      marginBottom: spacing.sm,
    },
    aiHead: {
      flexDirection: 'row',
      alignItems: 'center',
      gap: spacing.xs,
      marginBottom: spacing.xs,
    },
    aiLabel: {
      fontSize: typography.small,
      fontWeight: '700',
    },
    aiText: {
      fontSize: typography.caption,
      color: colors.text,
      lineHeight: 20,
    },
    aiExtra: {
      fontSize: typography.small,
      color: colors.textMuted,
      lineHeight: 18,
      marginTop: spacing.xs,
    },
    section: {
      marginBottom: spacing.sm,
    },
    sectionTitle: {
      fontSize: typography.small,
      fontWeight: '700',
      color: colors.textMuted,
      marginBottom: spacing.xs,
      letterSpacing: 0.3,
    },
    metricsRow: {
      flexDirection: 'row',
      flexWrap: 'wrap',
      gap: spacing.md,
    },
    metric: {
      minWidth: '28%',
      flex: 1,
    },
    metricLabel: {
      fontSize: typography.small,
      color: colors.textMuted,
      marginBottom: 2,
    },
    metricValue: {
      fontSize: typography.caption,
      fontWeight: '600',
      color: colors.text,
    },
    tagRow: {
      flexDirection: 'row',
      flexWrap: 'wrap',
      gap: spacing.xs,
      marginTop: spacing.xs,
    },
    tag: {
      paddingHorizontal: spacing.sm,
      paddingVertical: spacing.xs,
      borderRadius: radius.full,
      borderWidth: 1,
    },
    tagText: {
      fontSize: typography.small,
      fontWeight: '600',
    },
    swipeZone: {
      minHeight: SWIPE_ZONE_MIN_HEIGHT,
      justifyContent: 'flex-end',
    },
    swipeBar: {
      flexDirection: 'row',
      alignItems: 'center',
      justifyContent: 'center',
      gap: spacing.xs,
      minHeight: SWIPE_ZONE_MIN_HEIGHT,
      paddingVertical: spacing.md,
      paddingHorizontal: spacing.md,
      borderTopWidth: StyleSheet.hairlineWidth,
      borderTopColor: colors.border,
      backgroundColor: colors.primarySoft,
    },
    swipeBarDone: {
      opacity: 0.95,
    },
    swipeBarText: {
      fontSize: typography.caption,
      fontWeight: '700',
    },
  });
}
