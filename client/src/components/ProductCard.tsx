import { Ionicons } from '@expo/vector-icons';
import { memo } from 'react';
import { Pressable, StyleSheet, Text, View } from 'react-native';
import { AppImage } from './AppImage';
import { StarRating } from './StarRating';
import type { AppTheme } from '../contexts/ThemeContext';
import { useTheme } from '../contexts/ThemeContext';
import { radius, spacing, typography } from '../constants/theme';
import { resolveProductPlatformLabel, resolveProductShopLabel } from '../constants/platforms';
import { useThemedStyles } from '../hooks/useThemedStyles';
import type { ProductItem } from '../types/product';
import { getProductImages } from '../utils/productImages';

const LIST_IMAGE = 92;

interface ProductCardProps {
  item: ProductItem;
  onPress?: () => void;
  /** list：比价列表行；card：圆角卡片 */
  variant?: 'list' | 'card';
  showDivider?: boolean;
}

function ProductCardComponent({
  item,
  onPress,
  variant = 'list',
  showDivider = true,
}: ProductCardProps) {
  const { colors } = useTheme();
  const styles = useThemedStyles(createStyles);
  const savings =
    item.originalPrice != null && item.originalPrice > item.price
      ? Math.round(item.originalPrice - item.price)
      : null;
  const isHistoryLow =
    item.historyLowPrice != null && item.price <= item.historyLowPrice;
  const isList = variant === 'list';
  const priceParts = formatPriceParts(item.price);
  const imageUri = getProductImages(item)[0];
  const platformLabel = resolveProductPlatformLabel(item);
  const shopLabel = resolveProductShopLabel(item);

  return (
    <Pressable
      onPress={onPress}
      disabled={!onPress}
      style={({ pressed }) => [
        isList ? styles.listPressable : styles.cardPressable,
        pressed && onPress && styles.pressed,
        isList && showDivider && styles.listDivider,
      ]}
    >
      <View style={isList ? styles.listRow : styles.cardRow}>
        <View style={isList ? styles.imageWrapList : styles.imageWrapCard}>
          <AppImage
            uri={imageUri}
            style={styles.image}
            resizeMode="cover"
          />
        </View>

        <View style={styles.body}>
          <Text style={styles.title} numberOfLines={isList ? 2 : 2}>
            {item.title}
          </Text>

          <View style={styles.metaRow}>
            <StarRating rating={item.rating} reviewCount={item.sales} size={12} />
          </View>

          <View style={styles.priceRow}>
            <Text style={styles.priceSymbol}>¥</Text>
            <Text style={styles.priceInt}>{priceParts.int}</Text>
            <Text style={styles.priceDec}>{priceParts.dec}</Text>
            {item.originalPrice != null && item.originalPrice > item.price && (
              <Text style={styles.listPrice}>¥{item.originalPrice.toFixed(0)}</Text>
            )}
            {savings != null && savings > 0 && (
              <Text style={styles.savings}>省{savings}</Text>
            )}
          </View>

          <View style={styles.footerRow}>
            <Text style={styles.platform}>{platformLabel}</Text>
            {shopLabel && shopLabel !== platformLabel ? (
              <>
                <Text style={styles.dot}>·</Text>
                <Text style={styles.shopType} numberOfLines={1}>
                  {shopLabel}
                </Text>
              </>
            ) : null}
            {isHistoryLow && (
              <View style={styles.lowBadge}>
                <Text style={styles.lowBadgeText}>历史低价</Text>
              </View>
            )}
          </View>

          {!isList && item.tags.length > 0 && (
            <View style={styles.tags}>
              {item.tags.slice(0, 2).map((tag) => (
                <Text key={tag} style={styles.tagText}>
                  {tag}
                </Text>
              ))}
            </View>
          )}
        </View>

        {isList && onPress && (
          <View style={styles.chevronWrap}>
            <Ionicons name="chevron-forward" size={18} color={colors.textMuted} />
          </View>
        )}
      </View>
    </Pressable>
  );
}

function formatPriceParts(price: number) {
  const fixed = price.toFixed(2);
  const [int, dec] = fixed.split('.');
  return { int, dec: `.${dec}` };
}

export const ProductCard = memo(ProductCardComponent);

function createStyles(theme: AppTheme) {
  const { colors } = theme;
  return StyleSheet.create({
  pressed: {
    opacity: 0.92,
  },
  listPressable: {
    backgroundColor: colors.surface,
  },
  listDivider: {
    borderBottomWidth: StyleSheet.hairlineWidth,
    borderBottomColor: colors.border,
  },
  listRow: {
    flexDirection: 'row',
    alignItems: 'flex-start',
    paddingHorizontal: spacing.md,
    paddingVertical: spacing.md,
    gap: spacing.sm,
  },
  cardPressable: {
    backgroundColor: colors.surface,
    borderRadius: radius.md,
    marginBottom: spacing.md,
    borderWidth: 1,
    borderColor: colors.border,
  },
  cardRow: {
    flexDirection: 'row',
    alignItems: 'flex-start',
    padding: spacing.md,
    gap: spacing.sm,
  },
  imageWrapList: {
    width: LIST_IMAGE,
    height: LIST_IMAGE,
    flexShrink: 0,
    borderRadius: radius.sm,
    overflow: 'hidden',
    backgroundColor: colors.surfaceLight,
    borderWidth: 1,
    borderColor: colors.border,
  },
  imageWrapCard: {
    width: 88,
    height: 88,
    flexShrink: 0,
    borderRadius: radius.sm,
    overflow: 'hidden',
    backgroundColor: colors.surfaceLight,
    borderWidth: 1,
    borderColor: colors.border,
  },
  image: {
    width: '100%',
    height: '100%',
  },
  body: {
    flex: 1,
    minWidth: 0,
    gap: spacing.xs,
    paddingTop: 2,
  },
  title: {
    fontSize: typography.caption,
    fontWeight: '600',
    color: colors.text,
    lineHeight: 20,
  },
  metaRow: {
    minHeight: 16,
    justifyContent: 'center',
  },
  priceRow: {
    flexDirection: 'row',
    alignItems: 'baseline',
    flexWrap: 'wrap',
    gap: spacing.xs,
    marginTop: 2,
  },
  priceSymbol: {
    fontSize: typography.small,
    fontWeight: '600',
    color: colors.price,
  },
  priceInt: {
    fontSize: 20,
    fontWeight: '700',
    color: colors.price,
    letterSpacing: -0.5,
  },
  priceDec: {
    fontSize: typography.small,
    fontWeight: '600',
    color: colors.price,
    marginBottom: 1,
  },
  listPrice: {
    fontSize: typography.small,
    color: colors.textMuted,
    textDecorationLine: 'line-through',
    marginLeft: spacing.xs,
  },
  savings: {
    fontSize: 11,
    fontWeight: '600',
    color: colors.success,
    marginLeft: spacing.xs,
  },
  footerRow: {
    flexDirection: 'row',
    alignItems: 'center',
    flexWrap: 'wrap',
    gap: 2,
    marginTop: 2,
  },
  platform: {
    fontSize: typography.small,
    fontWeight: '600',
    color: colors.textSecondary,
  },
  dot: {
    fontSize: typography.small,
    color: colors.textMuted,
  },
  shopType: {
    flex: 1,
    fontSize: typography.small,
    color: colors.textMuted,
  },
  lowBadge: {
    marginLeft: spacing.xs,
    paddingHorizontal: 6,
    paddingVertical: 2,
    borderRadius: radius.sm,
    backgroundColor: colors.successMuted,
    borderWidth: 1,
    borderColor: colors.successBorder,
  },
  lowBadgeText: {
    fontSize: 10,
    fontWeight: '600',
    color: colors.success,
  },
  tags: {
    flexDirection: 'row',
    flexWrap: 'wrap',
    gap: spacing.sm,
    marginTop: spacing.xs,
  },
  tagText: {
    fontSize: typography.small,
    color: colors.textMuted,
  },
  chevronWrap: {
    alignSelf: 'center',
    flexShrink: 0,
    paddingLeft: spacing.xs,
  },
  });
}
