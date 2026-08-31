import { useCallback, useEffect, useRef, useState } from 'react';
import {
  Dimensions,
  FlatList,
  StyleSheet,
  Text,
  View,
  type LayoutChangeEvent,
  type NativeScrollEvent,
  type NativeSyntheticEvent,
} from 'react-native';
import { AppImage } from './AppImage';
import type { AppTheme } from '../contexts/ThemeContext';
import { radius, spacing, typography } from '../constants/theme';
import { useThemedStyles } from '../hooks/useThemedStyles';

const SCREEN_W = Dimensions.get('window').width;
const CAROUSEL_HEIGHT_CARD = 280;
const CAROUSEL_HEIGHT_HERO = SCREEN_W;
const AUTO_PLAY_MS = 5000;

interface ProductImageCarouselProps {
  images: string[];
  /** hero：顶栏大图全宽（淘宝详情样式） */
  variant?: 'card' | 'hero';
}

function carouselHeight(variant: 'card' | 'hero') {
  return variant === 'hero' ? CAROUSEL_HEIGHT_HERO : CAROUSEL_HEIGHT_CARD;
}

export function ProductImageCarousel({
  images,
  variant = 'card',
}: ProductImageCarouselProps) {
  const styles = useThemedStyles(createStyles);
  const slideHeight = carouselHeight(variant);
  const listRef = useRef<FlatList<string>>(null);
  const timerRef = useRef<ReturnType<typeof setInterval> | null>(null);
  const [layoutWidth, setLayoutWidth] = useState(0);
  const [activeIndex, setActiveIndex] = useState(0);

  const clearAutoPlay = useCallback(() => {
    if (timerRef.current) {
      clearInterval(timerRef.current);
      timerRef.current = null;
    }
  }, []);

  const startAutoPlay = useCallback(() => {
    clearAutoPlay();
    if (images.length <= 1 || layoutWidth <= 0) return;

    timerRef.current = setInterval(() => {
      setActiveIndex((prev) => {
        const next = (prev + 1) % images.length;
        listRef.current?.scrollToIndex({ index: next, animated: true });
        return next;
      });
    }, AUTO_PLAY_MS);
  }, [clearAutoPlay, images.length, layoutWidth]);

  useEffect(() => {
    startAutoPlay();
    return clearAutoPlay;
  }, [startAutoPlay, clearAutoPlay]);

  const onLayout = (e: LayoutChangeEvent) => {
    const w = e.nativeEvent.layout.width;
    if (w > 0) setLayoutWidth(w);
  };

  const onScrollEnd = (e: NativeSyntheticEvent<NativeScrollEvent>) => {
    if (layoutWidth <= 0) return;
    const idx = Math.round(e.nativeEvent.contentOffset.x / layoutWidth);
    setActiveIndex(idx);
    startAutoPlay();
  };

  if (images.length === 0) {
    return (
      <View style={[styles.wrap, styles.empty]}>
        <Text style={styles.emptyText}>暂无图片</Text>
      </View>
    );
  }

  return (
    <View
      style={[
        styles.wrap,
        variant === 'hero' ? styles.wrapHero : styles.wrapCard,
        { height: slideHeight },
      ]}
      onLayout={onLayout}
    >
      {layoutWidth > 0 && (
        <FlatList
          ref={listRef}
          data={images}
          horizontal
          pagingEnabled
          showsHorizontalScrollIndicator={false}
          keyExtractor={(uri, i) => `${uri}-${i}`}
          onMomentumScrollEnd={onScrollEnd}
          getItemLayout={(_, index) => ({
            length: layoutWidth,
            offset: layoutWidth * index,
            index,
          })}
          renderItem={({ item }) => (
            <View style={{ width: layoutWidth, height: slideHeight }}>
              <AppImage uri={item} style={styles.slideImage} resizeMode="cover" />
            </View>
          )}
        />
      )}

      {images.length > 1 && (
        <View style={styles.dots} pointerEvents="none">
          {images.map((_, i) => (
            <View
              key={i}
              style={[styles.dot, i === activeIndex && styles.dotActive]}
            />
          ))}
        </View>
      )}

      {images.length > 1 && (
        <View style={styles.badge} pointerEvents="none">
          <Text style={styles.badgeText}>
            {activeIndex + 1}/{images.length}
          </Text>
        </View>
      )}
    </View>
  );
}

function createStyles(theme: AppTheme) {
  const { colors } = theme;
  return StyleSheet.create({
  wrap: {
    width: '100%',
    overflow: 'hidden',
    backgroundColor: colors.surface,
  },
  wrapHero: {
    borderRadius: 0,
    marginBottom: 0,
  },
  wrapCard: {
    height: CAROUSEL_HEIGHT_CARD,
    borderRadius: radius.lg,
    marginBottom: spacing.lg,
  },
  slideImage: {
    width: '100%',
    height: '100%',
  },
  dots: {
    position: 'absolute',
    bottom: spacing.sm,
    left: 0,
    right: 0,
    flexDirection: 'row',
    justifyContent: 'center',
    gap: 6,
  },
  dot: {
    width: 6,
    height: 6,
    borderRadius: 3,
    backgroundColor: 'rgba(255,255,255,0.4)',
  },
  dotActive: {
    backgroundColor: colors.primary,
    width: 16,
  },
  badge: {
    position: 'absolute',
    top: spacing.sm,
    right: spacing.sm,
    backgroundColor: 'rgba(0,0,0,0.45)',
    paddingHorizontal: spacing.sm,
    paddingVertical: 2,
    borderRadius: radius.full,
  },
  badgeText: {
    fontSize: typography.small,
    color: colors.text,
    fontWeight: '600',
  },
  empty: {
    alignItems: 'center',
    justifyContent: 'center',
  },
  emptyText: {
    color: colors.textMuted,
    fontSize: typography.body,
  },
  });
}
