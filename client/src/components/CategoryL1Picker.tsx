import { Ionicons } from '@expo/vector-icons';
import { useState } from 'react';
import {
  Modal,
  Pressable,
  ScrollView,
  StyleSheet,
  Text,
  View,
} from 'react-native';
import type { AppTheme } from '../contexts/ThemeContext';
import { useTheme } from '../contexts/ThemeContext';
import { CATEGORY_L1_OPTIONS } from '../constants/categories';
import { radius, spacing, typography } from '../constants/theme';
import { useThemedStyles } from '../hooks/useThemedStyles';
import { SheetHeader } from './SheetHeader';

interface CategoryL1PickerProps {
  value: string;
  onChange: (value: string) => void;
  disabled?: boolean;
  showBorder?: boolean;
}

export function CategoryL1Picker({
  value,
  onChange,
  disabled,
  showBorder = true,
}: CategoryL1PickerProps) {
  const { colors } = useTheme();
  const styles = useThemedStyles(createStyles);
  const [pickerVisible, setPickerVisible] = useState(false);

  const displayValue = value?.trim() || '请选择';

  const handleSelect = (option: string) => {
    onChange(option);
    setPickerVisible(false);
  };

  return (
    <>
      <Pressable
        onPress={() => !disabled && setPickerVisible(true)}
        disabled={disabled}
        style={({ pressed }) => [
          styles.fieldRow,
          showBorder && styles.fieldBorder,
          pressed && !disabled && styles.pressed,
        ]}
      >
        <Text style={styles.fieldLabel}>一级类目</Text>
        <Text
          style={[
            styles.fieldValue,
            !value?.trim() && styles.fieldPlaceholder,
          ]}
          numberOfLines={1}
        >
          {displayValue}
        </Text>
        <Ionicons name="chevron-forward" size={16} color={colors.textMuted} />
      </Pressable>

      <Modal
        visible={pickerVisible}
        transparent
        animationType="slide"
        onRequestClose={() => setPickerVisible(false)}
      >
        <View style={styles.overlay}>
          <View style={styles.sheet}>
            <SheetHeader
              title="选择一级类目"
              subtitle="请从固定类目中选择"
              onClose={() => setPickerVisible(false)}
            />
            <ScrollView
              style={styles.list}
              showsVerticalScrollIndicator={false}
            >
              {CATEGORY_L1_OPTIONS.map((option, index) => {
                const selected = value === option;
                return (
                  <Pressable
                    key={option}
                    onPress={() => handleSelect(option)}
                    style={({ pressed }) => [
                      styles.optionRow,
                      index < CATEGORY_L1_OPTIONS.length - 1 && styles.optionBorder,
                      selected && styles.optionSelected,
                      pressed && styles.pressed,
                    ]}
                  >
                    <Text
                      style={[
                        styles.optionText,
                        selected && styles.optionTextSelected,
                      ]}
                    >
                      {option}
                    </Text>
                    {selected ? (
                      <Ionicons
                        name="checkmark"
                        size={20}
                        color={colors.primary}
                      />
                    ) : null}
                  </Pressable>
                );
              })}
            </ScrollView>
          </View>
        </View>
      </Modal>
    </>
  );
}

function createStyles(theme: AppTheme) {
  const { colors } = theme;
  return StyleSheet.create({
    fieldRow: {
      flexDirection: 'row',
      alignItems: 'center',
      paddingVertical: spacing.md,
      paddingHorizontal: spacing.md,
      minHeight: 48,
      gap: spacing.sm,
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
    fieldValue: {
      flex: 1,
      fontSize: typography.body,
      color: colors.text,
      textAlign: 'right',
      fontWeight: '500',
    },
    fieldPlaceholder: {
      color: colors.textMuted,
      fontWeight: '400',
    },
    overlay: {
      flex: 1,
      backgroundColor: colors.overlay,
      justifyContent: 'flex-end',
    },
    sheet: {
      backgroundColor: colors.surface,
      borderTopLeftRadius: radius.lg,
      borderTopRightRadius: radius.lg,
      maxHeight: '70%',
      paddingHorizontal: spacing.lg,
      paddingBottom: spacing.lg,
    },
    list: {
      flexGrow: 0,
      maxHeight: 420,
    },
    optionRow: {
      flexDirection: 'row',
      alignItems: 'center',
      justifyContent: 'space-between',
      paddingVertical: spacing.md,
      paddingHorizontal: spacing.sm,
      minHeight: 48,
    },
    optionBorder: {
      borderBottomWidth: StyleSheet.hairlineWidth,
      borderBottomColor: colors.border,
    },
    optionSelected: {
      backgroundColor: colors.primaryMuted,
      borderRadius: radius.sm,
    },
    optionText: {
      fontSize: typography.body,
      color: colors.text,
    },
    optionTextSelected: {
      fontWeight: '700',
      color: colors.primary,
    },
    pressed: {
      opacity: 0.9,
    },
  });
}
