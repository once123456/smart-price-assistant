import { StyleSheet, Text, View } from 'react-native';
import type { AppTheme } from '../contexts/ThemeContext';
import { spacing, typography } from '../constants/theme';
import { useThemedStyles } from '../hooks/useThemedStyles';
import type { RecognizeResult } from '../types/recognize';

const FIELDS: { key: keyof RecognizeResult; label: string }[] = [
  { key: 'productTitle', label: '商品名称' },
  { key: 'categoryL1', label: '一级类目' },
  { key: 'categoryL2', label: '二级类目' },
  { key: 'categoryL3', label: '三级类目' },
  { key: 'brand', label: '品牌' },
  { key: 'color', label: '颜色' },
  { key: 'style', label: '款式' },
  { key: 'scene', label: '适用场景' },
  { key: 'spec', label: '规格' },
  { key: 'material', label: '材质' },
  { key: 'description', label: '商品描述' },
];

function displayValue(value: string | number | undefined): string {
  if (value === undefined || value === null || String(value).trim() === '') {
    return '未识别';
  }
  return String(value);
}

interface AttributeCardProps {
  result: RecognizeResult;
}

/** 淘宝「商品参数」表格式列表 */
export function AttributeCard({ result }: AttributeCardProps) {
  const styles = useThemedStyles(createStyles);

  return (
    <View style={styles.table}>
      {FIELDS.map(({ key, label }, index) => {
        const value = displayValue(result[key] as string);
        const missing = value === '未识别';
        return (
          <View
            key={key}
            style={[styles.row, index < FIELDS.length - 1 && styles.rowBorder]}
          >
            <Text style={styles.label}>{label}</Text>
            <Text style={[styles.value, missing && styles.valueMissing]}>{value}</Text>
          </View>
        );
      })}
    </View>
  );
}

function createStyles(theme: AppTheme) {
  const { colors } = theme;
  return StyleSheet.create({
    table: {
      backgroundColor: colors.surface,
    },
    row: {
      flexDirection: 'row',
      alignItems: 'flex-start',
      paddingVertical: spacing.md,
      paddingHorizontal: spacing.md,
      minHeight: 44,
    },
    rowBorder: {
      borderBottomWidth: StyleSheet.hairlineWidth,
      borderBottomColor: colors.border,
    },
    label: {
      width: 88,
      fontSize: typography.caption,
      color: colors.textMuted,
      lineHeight: 20,
    },
    value: {
      flex: 1,
      fontSize: typography.body,
      color: colors.text,
      fontWeight: '500',
      lineHeight: 22,
    },
    valueMissing: {
      color: colors.textMuted,
      fontWeight: '400',
    },
  });
}
