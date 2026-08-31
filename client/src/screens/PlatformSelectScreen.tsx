import { RouteProp, useNavigation, useRoute } from '@react-navigation/native';
import type { NativeStackNavigationProp } from '@react-navigation/native-stack';
import { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import { Animated, StyleSheet, View } from 'react-native';
import { SafeAreaView } from 'react-native-safe-area-context';
import { EmptyState } from '../components/EmptyState';
import { ErrorState } from '../components/ErrorState';
import { PlatformCandidateBox } from '../components/PlatformCandidateBox';
import { PlatformCarousel } from '../components/PlatformCarousel';
import { PrimaryButton } from '../components/PrimaryButton';
import { CaptureFlowHeaderRight } from '../components/CaptureFlowHomeButton';
import { ScreenHeader } from '../components/ScreenHeader';
import { StagedLoadingView } from '../components/StagedLoadingView';
import type { AppTheme } from '../contexts/ThemeContext';
import { useTheme } from '../contexts/ThemeContext';
import { getPlatformTheme } from '../constants/platforms';
import { PLATFORM_LOADING_STAGES } from '../constants/platformLoadingStages';
import { spacing } from '../constants/theme';
import { useStagedProgress } from '../hooks/useStagedProgress';
import { useThemedStyles } from '../hooks/useThemedStyles';
import type { RootStackParamList } from '../navigation/types';
import { getErrorMessage } from '../services/api';
import { fetchPlatformSummary } from '../services/platformSummary';
import type {
  BestOfferSummary,
  PlatformAiDecision,
  PlatformOffer,
  PlatformSummary,
} from '../types/platformSummary';

type Nav = NativeStackNavigationProp<RootStackParamList>;
type Route = RouteProp<RootStackParamList, 'PlatformSelect'>;

export function PlatformSelectScreen() {
  const { colors } = useTheme();
  const styles = useThemedStyles(createStyles);
  const navigation = useNavigation<Nav>();
  const route = useRoute<Route>();
  const { taskId, cardAction, attributes, filters } = route.params;

  const [platforms, setPlatforms] = useState<PlatformSummary[]>([]);
  const [platformOffers, setPlatformOffers] = useState<PlatformOffer[]>([]);
  const [aiDecision, setAiDecision] = useState<PlatformAiDecision | null>(null);
  const [bestOfferSummary, setBestOfferSummary] = useState<BestOfferSummary | null>(null);
  const [selectedKeys, setSelectedKeys] = useState<string[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [loaderVisible, setLoaderVisible] = useState(true);
  const loaderOpacity = useRef(new Animated.Value(1)).current;

  const handleLoaderFinished = useCallback(() => {
    Animated.timing(loaderOpacity, {
      toValue: 0,
      duration: 200,
      useNativeDriver: true,
    }).start(({ finished }) => {
      if (finished) setLoaderVisible(false);
    });
  }, [loaderOpacity]);

  const stagedProgress = useStagedProgress({
    stages: PLATFORM_LOADING_STAGES,
    active: loading,
    onFinished: handleLoaderFinished,
  });

  const applySummary = useCallback((res: Awaited<ReturnType<typeof fetchPlatformSummary>>) => {
    setPlatforms(res.platforms);
    setPlatformOffers(res.platformOffers ?? []);
    setAiDecision(res.aiDecision ?? null);
    setBestOfferSummary(res.bestOfferSummary ?? null);
  }, []);

  const load = useCallback(async () => {
    setLoading(true);
    setLoaderVisible(true);
    loaderOpacity.setValue(1);
    setError(null);
    try {
      const res = await fetchPlatformSummary(taskId);
      applySummary(res);
      setSelectedKeys([]);
    } catch (err) {
      setError(getErrorMessage(err));
      setPlatforms([]);
      setPlatformOffers([]);
      setAiDecision(null);
      setBestOfferSummary(null);
    } finally {
      setLoading(false);
    }
  }, [taskId, applySummary, loaderOpacity]);

  const refreshAfterPreference = useCallback(async () => {
    try {
      const res = await fetchPlatformSummary(taskId);
      applySummary(res);
    } catch {
      // 勾选已持久化；刷新失败时保留当前 UI，用户可手动重试
    }
  }, [taskId, applySummary]);

  useEffect(() => {
    load();
  }, [load]);

  const selectedPlatforms = useMemo(
    () => platforms.filter((p) => selectedKeys.includes(p.platformKey)),
    [platforms, selectedKeys],
  );

  const handleSwipeUpSelect = useCallback((index: number) => {
    const key = platforms[index]?.platformKey;
    if (!key) return;
    setSelectedKeys((prev) => (prev.includes(key) ? prev : [...prev, key]));
  }, [platforms]);

  const handleSwipeDownDeselect = useCallback((index: number) => {
    const key = platforms[index]?.platformKey;
    if (!key) return;
    setSelectedKeys((prev) => (prev.includes(key) ? prev.filter((k) => k !== key) : prev));
  }, [platforms]);

  const handleRemoveFromBox = useCallback((platformKey: string) => {
    setSelectedKeys((prev) => prev.filter((k) => k !== platformKey));
  }, []);

  const handleCompareNow = () => {
    if (selectedPlatforms.length === 0) return;
    navigation.navigate('ProductList', {
      taskId,
      cardAction,
      attributes,
      filters,
      platforms: selectedPlatforms.map((p) => p.platformKey),
      platformLabels: selectedPlatforms.map((p) => p.platformLabel),
      initialSort: 'recommend',
    });
  };

  const footerTheme =
    selectedPlatforms.length === 1
      ? getPlatformTheme(selectedPlatforms[0].platformKey, colors.primary)
      : null;

  if (error && !loading) {
    return (
      <SafeAreaView style={styles.safe}>
        <ScreenHeader
          title="选择平台"
          onBack={() => navigation.goBack()}
          rightAction={<CaptureFlowHeaderRight />}
        />
        <ErrorState message={error} onRetry={load} onBack={() => navigation.goBack()} />
      </SafeAreaView>
    );
  }

  return (
    <SafeAreaView style={styles.safe} edges={['left', 'right', 'bottom']}>
      <ScreenHeader
        title="选择平台"
        subtitle={
          loaderVisible
            ? `${stagedProgress.currentLabel}…`
            : '左右浏览 · 上滑加入 · 下滑移出'
        }
        onBack={() => navigation.goBack()}
        rightAction={<CaptureFlowHeaderRight />}
      />

      {loaderVisible ? (
        <Animated.View style={[styles.loadingWrap, { opacity: loaderOpacity }]}>
          <StagedLoadingView
            stages={PLATFORM_LOADING_STAGES}
            activeIndex={stagedProgress.activeIndex}
            completedCount={stagedProgress.completedCount}
            subtitle={`${stagedProgress.currentLabel}…`}
            hint={stagedProgress.currentHint}
            waitingOnLastStage={stagedProgress.waitingOnLastStage}
          />
        </Animated.View>
      ) : null}

      {!loaderVisible && platforms.length === 0 ? (
        <EmptyState
          title="暂无平台数据"
          message="未召回到可比价商品，请返回重试"
          actionLabel="返回"
          onAction={() => navigation.goBack()}
        />
      ) : !loaderVisible ? (
        <View style={styles.carouselArea}>
          <PlatformCarousel
            platforms={platforms}
            platformOffers={platformOffers}
            taskId={taskId}
            selectedPlatformKeys={selectedKeys}
            aiDecision={aiDecision}
            bestOfferSummary={bestOfferSummary}
            onActiveChange={() => {}}
            onSwipeUpSelect={handleSwipeUpSelect}
            onSwipeDownDeselect={handleSwipeDownDeselect}
            onPromotionPreferenceChange={refreshAfterPreference}
          />
        </View>
      ) : null}

      {!loaderVisible && platforms.length > 0 && (
        <View style={styles.footer}>
          <PlatformCandidateBox
            selected={selectedPlatforms}
            onRemove={handleRemoveFromBox}
          />
          <PrimaryButton
            title={
              selectedPlatforms.length > 1
                ? `立即比价（${selectedPlatforms.length}）`
                : '立即比价'
            }
            onPress={handleCompareNow}
            disabled={selectedPlatforms.length === 0}
            style={
              footerTheme ? { backgroundColor: footerTheme.accent } : undefined
            }
          />
        </View>
      )}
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
    loadingWrap: {
      flex: 1,
      alignItems: 'center',
      justifyContent: 'center',
      paddingHorizontal: spacing.lg,
    },
    carouselArea: {
      flex: 1,
    },
    footer: {
      paddingHorizontal: spacing.lg,
      paddingBottom: spacing.lg,
      paddingTop: spacing.sm,
      borderTopWidth: StyleSheet.hairlineWidth,
      borderTopColor: colors.border,
      backgroundColor: colors.surface,
      gap: spacing.sm,
    },
  });
}
