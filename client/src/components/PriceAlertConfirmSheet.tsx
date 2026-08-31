import {
  ActivityIndicator,
  Modal,
  Pressable,
  StyleSheet,
  Text,
  View,
} from 'react-native';
import { AppImage } from './AppImage';
import { PrimaryButton } from './PrimaryButton';
import { SheetHeader } from './SheetHeader';
import type { AppTheme } from '../contexts/ThemeContext';
import { useTheme } from '../contexts/ThemeContext';
import { radius, spacing, typography } from '../constants/theme';
import { useThemedStyles } from '../hooks/useThemedStyles';
import type { FollowScope } from '../types/follow';
import type { ProductItem } from '../types/product';
import { getProductImages } from '../utils/productImages';

interface PriceAlertConfirmSheetProps {
  visible: boolean;
  item: ProductItem;
  targetPrice: number;
  currentPrice: number;
  lowestPrice: number;
  defaultScope: FollowScope;
  loading?: boolean;
  forecastHint?: string;
  onClose: () => void;
  onConfirm: () => void;
  onMoreSettings: () => void;
}

export function PriceAlertConfirmSheet({
  visible,
  item,
  targetPrice,
  currentPrice,
  lowestPrice,
  defaultScope,
  loading,
  forecastHint,
  onClose,
  onConfirm,
  onMoreSettings,
}: PriceAlertConfirmSheetProps) {
  const { colors } = useTheme();
  const styles = useThemedStyles(createStyles);
  const savings = currentPrice > targetPrice ? currentPrice - targetPrice : 0;
  const gapToLow =
    lowestPrice > 0 && currentPrice > lowestPrice
      ? currentPrice - lowestPrice
      : 0;
  const scopeHint =
    defaultScope === 'spu'
      ? '同款全网任一渠道降至目标价时将通知您'
      : '当前店铺报价降至目标价时将通知您';

  return (
    <Modal visible={visible} transparent animationType="slide" onRequestClose={onClose}>
      <View style={styles.overlay}>
        <View style={styles.sheet}>
          <SheetHeader title="降价提醒" onClose={onClose} />

          <View style={styles.productRow}>
            <AppImage
              uri={getProductImages(item)[0]}
              style={styles.thumb}
              resizeMode="cover"
            />
            <Text style={styles.productTitle} numberOfLines={2}>
              {item.title}
            </Text>
          </View>

          <Text style={styles.sectionLabel}>有望达到最低价</Text>
          <Text style={styles.targetPrice}>¥ {targetPrice.toLocaleString()}</Text>
          <Text style={styles.priceMeta}>
            当前 ¥{currentPrice.toLocaleString()} · 30天最低 ¥
            {lowestPrice.toLocaleString()}
          </Text>
          {savings > 0 ? (
            <Text style={styles.savings}>预计可省 ¥{savings.toLocaleString()}</Text>
          ) : null}
          {gapToLow > 0 ? (
            <Text style={styles.hint}>距 30 天最低还差 ¥{gapToLow.toLocaleString()}</Text>
          ) : null}
          {forecastHint ? (
            <Text style={styles.hint}>{forecastHint}</Text>
          ) : null}
          <Text style={styles.scopeHint}>{scopeHint}</Text>

          <View style={styles.actions}>
            <PrimaryButton
              title="更多设置"
              variant="outline"
              onPress={onMoreSettings}
              disabled={loading}
              style={styles.actionBtn}
            />
            <PrimaryButton
              title="确认通知"
              onPress={onConfirm}
              loading={loading}
              style={styles.actionBtn}
            />
          </View>
          {loading ? (
            <ActivityIndicator color={colors.primary} style={styles.loader} />
          ) : null}
        </View>
      </View>
    </Modal>
  );
}

function createStyles(theme: AppTheme) {
  const { colors } = theme;
  return StyleSheet.create({
    overlay: {
      flex: 1,
      justifyContent: 'flex-end',
      backgroundColor: 'rgba(0,0,0,0.45)',
    },
    sheet: {
      backgroundColor: colors.surface,
      borderTopLeftRadius: radius.lg,
      borderTopRightRadius: radius.lg,
      paddingHorizontal: spacing.lg,
      paddingBottom: spacing.xxl,
      maxHeight: '88%',
    },
    productRow: {
      flexDirection: 'row',
      alignItems: 'center',
      gap: spacing.md,
      marginBottom: spacing.lg,
    },
    thumb: {
      width: 56,
      height: 56,
      borderRadius: radius.sm,
      backgroundColor: colors.border,
    },
    productTitle: {
      flex: 1,
      fontSize: typography.body,
      fontWeight: '600',
      color: colors.text,
    },
    sectionLabel: {
      fontSize: typography.small,
      color: colors.textMuted,
      marginBottom: spacing.xs,
    },
    targetPrice: {
      fontSize: 36,
      fontWeight: '800',
      color: colors.success,
      letterSpacing: -0.5,
    },
    priceMeta: {
      fontSize: typography.caption,
      color: colors.textSecondary,
      marginTop: spacing.xs,
    },
    savings: {
      fontSize: typography.body,
      fontWeight: '700',
      color: colors.primary,
      marginTop: spacing.sm,
    },
    hint: {
      fontSize: typography.small,
      color: colors.textMuted,
      marginTop: spacing.xs,
    },
    scopeHint: {
      fontSize: typography.small,
      color: colors.textSecondary,
      marginTop: spacing.md,
      lineHeight: 20,
    },
    actions: {
      flexDirection: 'row',
      gap: spacing.md,
      marginTop: spacing.xl,
    },
    actionBtn: {
      flex: 1,
    },
    loader: {
      marginTop: spacing.sm,
    },
  });
}
