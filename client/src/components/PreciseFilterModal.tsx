import { useEffect, useState } from 'react';
import {
  Modal,
  Pressable,
  ScrollView,
  StyleSheet,
  Text,
  View,
} from 'react-native';
import type { AppTheme } from '../contexts/ThemeContext';
import { radius, spacing, typography } from '../constants/theme';
import { useThemedStyles } from '../hooks/useThemedStyles';
import type { ProductFilters } from '../types/filter';
import type { RecognizeResult } from '../types/recognize';
import { PrimaryButton } from './PrimaryButton';
import { SheetHeader } from './SheetHeader';

interface PreciseFilterModalProps {
  visible: boolean;
  result: RecognizeResult | null;
  onClose: () => void;
  onConfirm: (filters: ProductFilters) => void;
}

function buildColorOptions(result: RecognizeResult | null): string[] {
  const base = ['白色', '黑色', '灰色', '红色', '蓝色'];
  if (result?.color && !base.includes(result.color)) {
    return [result.color, ...base];
  }
  return base;
}

function buildSpecOptions(result: RecognizeResult | null): string[] {
  if (!result) return ['均码', '标准版'];
  const cat = result.categoryL2;
  if (cat.includes('鞋') || cat.includes('运动')) {
    return ['36', '37', '38', '39', '40', '41', '42'];
  }
  if (cat.includes('耳机')) {
    return ['标准版', '降噪版', '运动版'];
  }
  if (cat.includes('键盘')) {
    return ['87键', '104键', '红轴', '茶轴', '青轴'];
  }
  return [result.spec || '标准版', '升级版'];
}

export function PreciseFilterModal({
  visible,
  result,
  onClose,
  onConfirm,
}: PreciseFilterModalProps) {
  const styles = useThemedStyles(createStyles);
  const [selectedColor, setSelectedColor] = useState<string | null>(null);
  const [selectedSpec, setSelectedSpec] = useState<string | null>(null);

  const colorOptions = buildColorOptions(result);
  const specOptions = buildSpecOptions(result);

  useEffect(() => {
    if (visible && result) {
      setSelectedColor(result.color || null);
      setSelectedSpec(result.spec || null);
    }
  }, [visible, result]);

  const handleConfirm = () => {
    const filters: ProductFilters = {};
    if (selectedColor) filters.color = selectedColor;
    if (selectedSpec) filters.keyword = selectedSpec;
    onConfirm(filters);
  };

  return (
    <Modal visible={visible} transparent animationType="slide" onRequestClose={onClose}>
      <View style={styles.overlay}>
        <View style={styles.sheet}>
          <SheetHeader title="筛选条件" subtitle="选择颜色与规格缩小比价范围" onClose={onClose} />

          <ScrollView style={styles.scroll}>
            <Text style={styles.sectionLabel}>颜色</Text>
            <View style={styles.chips}>
              {colorOptions.map((c) => (
                <Chip
                  key={c}
                  label={c}
                  selected={selectedColor === c}
                  onPress={() => setSelectedColor(selectedColor === c ? null : c)}
                />
              ))}
            </View>

            <Text style={styles.sectionLabel}>规格 / 尺码</Text>
            <View style={styles.chips}>
              {specOptions.map((s) => (
                <Chip
                  key={s}
                  label={s}
                  selected={selectedSpec === s}
                  onPress={() => setSelectedSpec(selectedSpec === s ? null : s)}
                />
              ))}
            </View>
          </ScrollView>

          <View style={styles.actions}>
            <PrimaryButton title="取消" onPress={onClose} variant="outline" style={styles.btn} />
            <PrimaryButton title="应用筛选" onPress={handleConfirm} style={styles.btn} />
          </View>
        </View>
      </View>
    </Modal>
  );
}

function Chip({
  label,
  selected,
  onPress,
}: {
  label: string;
  selected: boolean;
  onPress: () => void;
}) {
  const styles = useThemedStyles(createStyles);
  return (
    <Pressable
      onPress={onPress}
      style={[styles.chip, selected && styles.chipSelected]}
    >
      <Text style={[styles.chipText, selected && styles.chipTextSelected]}>{label}</Text>
    </Pressable>
  );
}

function createStyles(theme: AppTheme) {
  const { colors } = theme;
  return StyleSheet.create({
  overlay: {
    flex: 1,
    backgroundColor: colors.overlay,
    justifyContent: 'flex-end',
  },
  sheet: {
    backgroundColor: colors.surface,
    borderTopLeftRadius: radius.lg,
    borderTopRightRadius: radius.lg,
    padding: spacing.lg,
    maxHeight: '80%',
  },
  scroll: {
    maxHeight: 280,
  },
  sectionLabel: {
    fontSize: typography.caption,
    fontWeight: '600',
    color: colors.textSecondary,
    marginBottom: spacing.sm,
    marginTop: spacing.sm,
  },
  chips: {
    flexDirection: 'row',
    flexWrap: 'wrap',
    gap: spacing.sm,
    marginBottom: spacing.md,
  },
  chip: {
    paddingHorizontal: spacing.md,
    paddingVertical: spacing.sm,
    borderRadius: radius.full,
    backgroundColor: colors.background,
    borderWidth: 1,
    borderColor: colors.border,
  },
  chipSelected: {
    backgroundColor: colors.primary,
    borderColor: colors.primary,
  },
  chipText: {
    fontSize: typography.caption,
    color: colors.textSecondary,
  },
  chipTextSelected: {
    color: colors.text,
    fontWeight: '600',
  },
  actions: {
    flexDirection: 'row',
    gap: spacing.md,
    marginTop: spacing.lg,
  },
  btn: {
    flex: 1,
  },
  });
}
