import { RouteProp, useNavigation, useRoute } from '@react-navigation/native';
import type { NativeStackNavigationProp } from '@react-navigation/native-stack';
import { useCallback, useEffect, useState } from 'react';
import { ScrollView, StyleSheet, Text, View } from 'react-native';
import { SafeAreaView } from 'react-native-safe-area-context';
import { ErrorState } from '../components/ErrorState';
import { LoadingOverlay } from '../components/LoadingOverlay';
import { PriceTrendChart } from '../components/PriceTrendChart';
import { ScreenHeader } from '../components/ScreenHeader';
import type { AppTheme } from '../contexts/ThemeContext';
import { radius, spacing, typography } from '../constants/theme';
import { useThemedStyles } from '../hooks/useThemedStyles';
import type { RootStackParamList } from '../navigation/types';
import { getErrorMessage } from '../services/api';
import { fetchPriceTrend } from '../services/priceTrend';
import type { PriceTrendResponse } from '../types/priceTrend';

type Nav = NativeStackNavigationProp<RootStackParamList>;
type Route = RouteProp<RootStackParamList, 'PriceTrend'>;

export function PriceTrendScreen() {
  const styles = useThemedStyles(createStyles);
  const navigation = useNavigation<Nav>();
  const route = useRoute<Route>();
  const { taskId, productId, title } = route.params;

  const [data, setData] = useState<PriceTrendResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const load = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const res = await fetchPriceTrend(taskId, productId, title);
      setData(res);
    } catch (err) {
      setError(getErrorMessage(err));
    } finally {
      setLoading(false);
    }
  }, [taskId, productId, title]);

  useEffect(() => {
    load();
  }, [load]);

  if (error && !data) {
    return (
      <SafeAreaView style={styles.safe}>
        <ScreenHeader title="价格走势" onBack={() => navigation.goBack()} />
        <ErrorState message={error} onRetry={load} onBack={() => navigation.goBack()} />
      </SafeAreaView>
    );
  }

  return (
    <SafeAreaView style={styles.safe} edges={['left', 'right', 'bottom']}>
      <ScreenHeader
        title="价格走势"
        subtitle={data?.title}
        onBack={() => navigation.goBack()}
      />
      <ScrollView contentContainerStyle={styles.scroll}>
        {data && (
          <>
            <View style={styles.statsRow}>
              <StatBox label="当前价" value={`¥${data.currentPrice}`} highlight />
              <StatBox label="历史最低" value={`¥${data.lowestPrice}`} />
              <StatBox label="最低价距今" value={`${data.lowestPriceDaysAgo} 天`} />
            </View>
            <PriceTrendChart points={data.points} />
          </>
        )}
      </ScrollView>
      <LoadingOverlay visible={loading && !data} message="加载价格走势…" />
    </SafeAreaView>
  );
}

function StatBox({
  label,
  value,
  highlight,
}: {
  label: string;
  value: string;
  highlight?: boolean;
}) {
  const styles = useThemedStyles(createStyles);
  return (
    <View style={[styles.statBox, highlight && styles.statHighlight]}>
      <Text style={styles.statLabel}>{label}</Text>
      <Text style={[styles.statValue, highlight && styles.statValueHi]}>{value}</Text>
    </View>
  );
}

function createStyles(theme: AppTheme) {
  const { colors } = theme;
  return StyleSheet.create({
  safe: {
    flex: 1,
    backgroundColor: colors.background,
  },
  scroll: {
    padding: spacing.lg,
    paddingBottom: spacing.xxl,
  },
  statsRow: {
    flexDirection: 'row',
    gap: spacing.sm,
    marginBottom: spacing.lg,
  },
  statBox: {
    flex: 1,
    backgroundColor: colors.surface,
    borderRadius: radius.md,
    padding: spacing.md,
    borderWidth: 1,
    borderColor: colors.border,
  },
  statHighlight: {
    borderColor: colors.primary,
  },
  statLabel: {
    fontSize: typography.small,
    color: colors.textMuted,
  },
  statValue: {
    fontSize: typography.body,
    fontWeight: '700',
    color: colors.text,
    marginTop: 4,
  },
  statValueHi: {
    color: colors.success,
  },
  });
}
