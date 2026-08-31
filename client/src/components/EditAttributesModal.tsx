import { useEffect, useRef, useState } from 'react';
import {
  ActivityIndicator,
  KeyboardAvoidingView,
  Modal,
  Platform,
  Pressable,
  ScrollView,
  StyleSheet,
  Text,
  TextInput,
  View,
} from 'react-native';
import type { AppTheme } from '../contexts/ThemeContext';
import { useTheme } from '../contexts/ThemeContext';
import { radius, spacing, typography } from '../constants/theme';
import { useThemedStyles } from '../hooks/useThemedStyles';
import { resolveCategoryL1Selection } from '../constants/categories';
import type { ProductAttributes, RecognizeResult } from '../types/recognize';
import { CategoryL1Picker } from './CategoryL1Picker';
import { SheetHeader } from './SheetHeader';

const MANUAL_FIELDS: { key: keyof ProductAttributes; label: string }[] = [
  { key: 'productTitle', label: '商品名称' },
  { key: 'categoryL2', label: '二级类目' },
  { key: 'categoryL3', label: '三级类目' },
  { key: 'brand', label: '品牌' },
  { key: 'color', label: '颜色' },
  { key: 'style', label: '款式' },
  { key: 'spec', label: '规格' },
  { key: 'material', label: '材质' },
  { key: 'scene', label: '适用场景' },
  { key: 'description', label: '商品描述' },
];

interface EditAttributesModalProps {
  visible: boolean;
  result: RecognizeResult | null;
  loading?: boolean;
  onClose: () => void;
  onSubmit: (payload: Partial<ProductAttributes>) => void;
}

export function EditAttributesModal({
  visible,
  result,
  loading,
  onClose,
  onSubmit,
}: EditAttributesModalProps) {
  const { colors } = useTheme();
  const styles = useThemedStyles(createStyles);
  const [form, setForm] = useState<Partial<ProductAttributes>>({});
  const initializedRef = useRef(false);

  useEffect(() => {
    if (!visible) {
      initializedRef.current = false;
      return;
    }
    if (initializedRef.current) return;
    if (result) {
      setForm({
        productTitle: result.productTitle,
        categoryL1: resolveCategoryL1Selection(result.categoryL1 ?? ''),
        categoryL2: result.categoryL2,
        categoryL3: result.categoryL3,
        brand: result.brand,
        color: result.color,
        style: result.style,
        spec: result.spec,
        material: result.material ?? '',
        scene: result.scene,
        description: result.description ?? '',
      });
      initializedRef.current = true;
    }
  }, [result, visible]);

  const busy = !!loading;

  return (
    <Modal visible={visible} transparent animationType="slide" onRequestClose={onClose}>
      <View style={styles.overlay}>
        <KeyboardAvoidingView
          behavior={Platform.OS === 'ios' ? 'padding' : undefined}
          style={styles.keyboard}
        >
          <View style={styles.sheet}>
            <SheetHeader
              title="编辑商品参数"
              subtitle="修改后将更新识别结果与推荐"
              onClose={onClose}
            />

            <ScrollView
              style={styles.scroll}
              contentContainerStyle={styles.scrollContent}
              keyboardShouldPersistTaps="handled"
              showsVerticalScrollIndicator={false}
            >
              <View style={styles.formCard}>
                <EditableRow
                  label="商品名称"
                  value={form.productTitle ?? ''}
                  onChangeText={(text) =>
                    setForm((prev) => ({ ...prev, productTitle: text }))
                  }
                  editable={!busy}
                  showBorder
                />
                <CategoryL1Picker
                  value={form.categoryL1 ?? ''}
                  onChange={(categoryL1) =>
                    setForm((prev) => ({ ...prev, categoryL1 }))
                  }
                  disabled={busy}
                  showBorder
                />
                {MANUAL_FIELDS.slice(1).map(({ key, label }, index) => (
                  <EditableRow
                    key={key}
                    label={label}
                    value={form[key] ?? ''}
                    onChangeText={(text) =>
                      setForm((prev) => ({ ...prev, [key]: text }))
                    }
                    editable={!busy}
                    showBorder={index < MANUAL_FIELDS.length - 2}
                  />
                ))}
              </View>
            </ScrollView>

            <View style={styles.bottomBar}>
              <Pressable
                onPress={onClose}
                disabled={busy}
                style={({ pressed }) => [
                  styles.btnSecondary,
                  busy && styles.btnDisabled,
                  pressed && !busy && styles.pressed,
                ]}
              >
                <Text style={styles.btnSecondaryText}>取消</Text>
              </Pressable>
              <Pressable
                onPress={() => onSubmit(form)}
                disabled={busy}
                style={({ pressed }) => [
                  styles.btnPrimary,
                  busy && styles.btnDisabled,
                  pressed && !busy && styles.pressed,
                ]}
              >
                {loading ? (
                  <ActivityIndicator color={colors.text} />
                ) : (
                  <Text style={styles.btnPrimaryText}>保存修改</Text>
                )}
              </Pressable>
            </View>
          </View>
        </KeyboardAvoidingView>
      </View>
    </Modal>
  );
}

function EditableRow({
  label,
  value,
  onChangeText,
  editable,
  showBorder,
}: {
  label: string;
  value: string;
  onChangeText: (text: string) => void;
  editable: boolean;
  showBorder: boolean;
}) {
  const { colors } = useTheme();
  const styles = useThemedStyles(createStyles);
  return (
    <View style={[styles.fieldRow, showBorder && styles.fieldBorder]}>
      <Text style={styles.fieldLabel}>{label}</Text>
      <TextInput
        style={styles.fieldInput}
        value={value}
        onChangeText={onChangeText}
        placeholder={`填写${label}`}
        placeholderTextColor={colors.textMuted}
        editable={editable}
      />
    </View>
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
  keyboard: {
    flex: 1,
    justifyContent: 'flex-end',
  },
  sheet: {
    backgroundColor: colors.surface,
    borderTopLeftRadius: radius.lg,
    borderTopRightRadius: radius.lg,
    maxHeight: '90%',
    paddingHorizontal: spacing.lg,
    paddingBottom: spacing.lg,
  },
  scroll: {
    flexGrow: 0,
    maxHeight: 400,
  },
  scrollContent: {
    paddingBottom: spacing.md,
  },
  formCard: {
    backgroundColor: colors.background,
    borderRadius: radius.md,
    borderWidth: 1,
    borderColor: colors.border,
    overflow: 'hidden',
  },
  fieldRow: {
    flexDirection: 'row',
    alignItems: 'center',
    paddingVertical: spacing.md,
    paddingHorizontal: spacing.md,
    minHeight: 48,
    gap: spacing.md,
  },
  fieldBorder: {
    borderBottomWidth: StyleSheet.hairlineWidth,
    borderBottomColor: colors.border,
  },
  fieldLabel: {
    width: 80,
    fontSize: typography.caption,
    color: colors.textMuted,
  },
  fieldInput: {
    flex: 1,
    fontSize: typography.body,
    color: colors.text,
    textAlign: 'right',
    paddingVertical: 0,
    minHeight: 24,
  },
  bottomBar: {
    flexDirection: 'row',
    gap: spacing.sm,
    paddingTop: spacing.sm,
    borderTopWidth: StyleSheet.hairlineWidth,
    borderTopColor: colors.border,
  },
  btnSecondary: {
    flex: 1,
    minHeight: 44,
    borderRadius: radius.sm,
    alignItems: 'center',
    justifyContent: 'center',
    backgroundColor: colors.background,
    borderWidth: 1,
    borderColor: colors.border,
  },
  btnSecondaryText: {
    fontSize: typography.body,
    fontWeight: '600',
    color: colors.text,
  },
  btnPrimary: {
    flex: 1.4,
    minHeight: 44,
    borderRadius: radius.sm,
    alignItems: 'center',
    justifyContent: 'center',
    backgroundColor: colors.primary,
    paddingHorizontal: spacing.sm,
  },
  btnPrimaryText: {
    fontSize: typography.body,
    fontWeight: '700',
    color: colors.text,
  },
  btnDisabled: {
    opacity: 0.5,
  },
  pressed: {
    opacity: 0.9,
  },
  });
}
