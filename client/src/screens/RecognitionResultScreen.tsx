import { Ionicons } from '@expo/vector-icons';
import { RouteProp, useNavigation, useRoute } from '@react-navigation/native';
import type { NativeStackNavigationProp } from '@react-navigation/native-stack';
import { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import {
  Animated,
  Pressable,
  ScrollView,
  StyleSheet,
  Text,
  View,
} from 'react-native';
import { SafeAreaView } from 'react-native-safe-area-context';
import { AppImage } from '../components/AppImage';
import { AttributeCard } from '../components/AttributeCard';
import { EditAttributesModal } from '../components/EditAttributesModal';
import { ErrorState } from '../components/ErrorState';
import { LoadingOverlay } from '../components/LoadingOverlay';
import { CaptureFlowHeaderRight } from '../components/CaptureFlowHomeButton';
import { RecognitionLoadingView } from '../components/RecognitionLoadingView';
import { ScreenHeader } from '../components/ScreenHeader';
import { useToast } from '../components/Toast';
import type { AppTheme } from '../contexts/ThemeContext';
import { useTheme } from '../contexts/ThemeContext';
import { RECOGNITION_LOADING_STAGES } from '../constants/recognitionLoadingStages';
import { radius, spacing, typography } from '../constants/theme';
import { useStagedProgress } from '../hooks/useStagedProgress';
import { useThemedStyles } from '../hooks/useThemedStyles';
import {
  RECOGNITION_PHASE_STAGE_INDEX,
  useRecognition,
} from '../hooks/useRecognition';
import type { RootStackParamList } from '../navigation/types';
import { getErrorMessage } from '../services/api';
import { updateHistoryRecognition } from '../services/history';
import {
  patchMobileAttributes,
  USE_MOBILE_BFF,
} from '../services/mobileResult';
import { updateAttributes } from '../services/recognize';
import type { ProductAttributes, RecognizeResult } from '../types/recognize';
import { pickHistoryImageUri } from '../utils/recognitionImage';

type Nav = NativeStackNavigationProp<RootStackParamList>;
type Route = RouteProp<RootStackParamList, 'RecognitionResult'>;

function buildHeadline(result: RecognizeResult): string {
  return result.productTitle?.trim() || '商品';
}

function buildSpecChips(result: RecognizeResult): string[] {
  const chips = [
    result.brand,
    result.color,
    result.spec,
    result.scene,
    result.material,
  ].filter((s) => s && String(s).trim()) as string[];
  return [...new Set(chips)].slice(0, 6);
}

export function RecognitionResultScreen() {
  const { colors } = useTheme();
  const styles = useThemedStyles(createStyles);
  const navigation = useNavigation<Nav>();
  const route = useRoute<Route>();
  const { taskId, imageUri } = route.params;
  const { showToast } = useToast();

  const {
    result,
    loading,
    error,
    phase,
    statusMessage,
    reload,
    applyResult,
    applyBundle,
    bundleVersion,
  } = useRecognition(taskId, imageUri);

  const [modalVisible, setModalVisible] = useState(false);
  const [updating, setUpdating] = useState(false);
  const [loaderVisible, setLoaderVisible] = useState(true);
  const loaderOpacity = useRef(new Animated.Value(1)).current;
  const contentOpacity = useRef(new Animated.Value(0)).current;

  const handleLoaderFinished = useCallback(() => {
    Animated.parallel([
      Animated.timing(loaderOpacity, {
        toValue: 0,
        duration: 240,
        useNativeDriver: true,
      }),
      Animated.timing(contentOpacity, {
        toValue: 1,
        duration: 320,
        useNativeDriver: true,
      }),
    ]).start(({ finished }) => {
      if (finished) setLoaderVisible(false);
    });
  }, [contentOpacity, loaderOpacity]);

  const stagedProgress = useStagedProgress({
    stages: RECOGNITION_LOADING_STAGES,
    active: loading && !result,
    minDwellMs: 650,
    onFinished: handleLoaderFinished,
  });

  const phaseFloorIndex = phase ? RECOGNITION_PHASE_STAGE_INDEX[phase] : 0;
  const displayActiveIndex = Math.max(stagedProgress.activeIndex, phaseFloorIndex);
  const displayCompletedCount = Math.max(
    stagedProgress.completedCount,
    phaseFloorIndex,
  );

  useEffect(() => {
    if (loading && !result) {
      setLoaderVisible(true);
      loaderOpacity.setValue(1);
      contentOpacity.setValue(0);
    }
  }, [loading, result, contentOpacity, loaderOpacity]);

  const cardCtx = useMemo(
    () =>
      result
        ? {
            taskId,
            result,
          }
        : null,
    [taskId, result],
  );

  const handleEditSubmit = async (payload: Partial<ProductAttributes>) => {
    if (!result) return;
    setUpdating(true);
    try {
      if (USE_MOBILE_BFF) {
        try {
          const bundle = await patchMobileAttributes(
            taskId,
            payload,
            bundleVersion,
          );
          applyBundle(bundle.recognition, bundle.cards, bundle.version);
          await updateHistoryRecognition(
            taskId,
            bundle.recognition,
            imageUri,
            { cards: bundle.cards, bundleVersion: bundle.version },
          );
          setModalVisible(false);
          showToast('已更新', 'success');
          return;
        } catch {
          /* fallback */
        }
      }
      const updated = await updateAttributes(taskId, imageUri, payload);
      applyResult(updated);
      await updateHistoryRecognition(taskId, updated, imageUri);
      setModalVisible(false);
      showToast('已更新', 'success');
    } catch (err) {
      showToast(getErrorMessage(err), 'error');
    } finally {
      setUpdating(false);
    }
  };

  const handleCompareNow = () => {
    if (!cardCtx) return;
    const attributes: ProductAttributes = {
      productTitle: cardCtx.result.productTitle,
      categoryL1: cardCtx.result.categoryL1,
      categoryL2: cardCtx.result.categoryL2,
      categoryL3: cardCtx.result.categoryL3,
      brand: cardCtx.result.brand,
      color: cardCtx.result.color,
      style: cardCtx.result.style,
      scene: cardCtx.result.scene,
      spec: cardCtx.result.spec,
      material: cardCtx.result.material,
    };
    navigation.navigate('PlatformSelect', {
      taskId: cardCtx.taskId,
      cardAction: { type: 'lowest_price' },
      attributes,
    });
  };

  if (error && !result) {
    return (
      <SafeAreaView style={styles.safe}>
        <ScreenHeader
          title="识别结果"
          onBack={() => navigation.goBack()}
          rightAction={<CaptureFlowHeaderRight />}
        />
        <ErrorState
          title="识别失败"
          message={error}
          onRetry={reload}
          onBack={() => navigation.goBack()}
        />
      </SafeAreaView>
    );
  }

  if (loading && !result) {
    return (
      <SafeAreaView style={styles.safe} edges={['left', 'right', 'bottom']}>
        <ScreenHeader
          title="识别结果"
          subtitle="AI 识物中"
          onBack={() => navigation.goBack()}
          rightAction={<CaptureFlowHeaderRight />}
        />
        <RecognitionLoadingView
          imageUri={imageUri}
          stages={RECOGNITION_LOADING_STAGES}
          activeIndex={displayActiveIndex}
          completedCount={displayCompletedCount}
          subtitle={statusMessage || stagedProgress.currentLabel}
          hint={stagedProgress.currentHint}
          waitingOnLastStage={stagedProgress.waitingOnLastStage}
        />
      </SafeAreaView>
    );
  }

  if (!result) {
    return (
      <SafeAreaView style={styles.safe}>
        <ScreenHeader
          title="识别结果"
          onBack={() => navigation.goBack()}
          rightAction={<CaptureFlowHeaderRight />}
        />
        <ErrorState
          title="无识别数据"
          message="未获取到商品信息，请重新上传"
          onBack={() => navigation.goBack()}
        />
      </SafeAreaView>
    );
  }

  const headline = buildHeadline(result);
  const specChips = buildSpecChips(result);
  const displayImageUri = imageUri || pickHistoryImageUri(result, '');
  const showLoader = loaderVisible;

  return (
    <SafeAreaView style={styles.safe} edges={['left', 'right', 'bottom']}>
      <ScreenHeader
        title="识别结果"
        subtitle={result.productTitle}
        onBack={() => navigation.goBack()}
        rightAction={<CaptureFlowHeaderRight />}
      />

      {showLoader ? (
        <Animated.View
          style={[styles.loaderLayer, { opacity: loaderOpacity }]}
          pointerEvents={loaderVisible ? 'auto' : 'none'}
        >
          <RecognitionLoadingView
            imageUri={displayImageUri || imageUri}
            stages={RECOGNITION_LOADING_STAGES}
            activeIndex={displayActiveIndex}
            completedCount={displayCompletedCount}
            subtitle={statusMessage || stagedProgress.currentLabel}
            hint={stagedProgress.currentHint}
            waitingOnLastStage={stagedProgress.waitingOnLastStage}
          />
        </Animated.View>
      ) : null}

      <Animated.View
        style={[
          styles.contentLayer,
          { opacity: loaderVisible ? contentOpacity : 1 },
        ]}
        pointerEvents={loaderVisible ? 'none' : 'auto'}
      >
      <ScrollView
        style={styles.scroll}
        contentContainerStyle={styles.scrollContent}
        showsVerticalScrollIndicator={false}
      >
        <View style={styles.heroWrap}>
          <AppImage uri={displayImageUri || imageUri} style={styles.heroImage} resizeMode="cover" />
        </View>

        <View style={styles.mainCard}>
          <Text style={styles.headline}>{headline}</Text>

          <View style={styles.aiRow}>
            <View style={styles.aiTag}>
              <Ionicons name="sparkles" size={12} color={colors.primary} />
              <Text style={styles.aiTagText}>AI 识物</Text>
            </View>
            <Text style={styles.aiHint}>确认信息后即可跨平台比价</Text>
          </View>

          {specChips.length > 0 && (
            <ScrollView
              horizontal
              showsHorizontalScrollIndicator={false}
              contentContainerStyle={styles.chipScroll}
            >
              {specChips.map((chip) => (
                <View key={chip} style={styles.chip}>
                  <Text style={styles.chipText}>{chip}</Text>
                </View>
              ))}
            </ScrollView>
          )}
        </View>

        <View style={styles.paramBlock}>
          <View style={styles.paramHead}>
            <Text style={styles.paramTitle}>商品参数</Text>
            <Pressable
              onPress={() => setModalVisible(true)}
              hitSlop={8}
              style={({ pressed }) => [styles.paramEdit, pressed && styles.pressed]}
            >
              <Text style={styles.paramEditText}>编辑</Text>
              <Ionicons name="chevron-forward" size={14} color={colors.primary} />
            </Pressable>
          </View>
          <AttributeCard result={result} />
        </View>
      </ScrollView>

      <View style={styles.bottomBar}>
        <Pressable
          onPress={() => setModalVisible(true)}
          style={({ pressed }) => [styles.bottomSecondary, pressed && styles.pressed]}
        >
          <Ionicons name="create-outline" size={20} color={colors.text} />
          <Text style={styles.bottomSecondaryText}>修改信息</Text>
        </Pressable>
        <Pressable
          onPress={handleCompareNow}
          style={({ pressed }) => [styles.bottomPrimary, pressed && styles.pressed]}
        >
          <Text style={styles.bottomPrimaryText}>立即比价</Text>
        </Pressable>
      </View>

      <EditAttributesModal
        visible={modalVisible}
        result={result}
        loading={updating}
        onClose={() => setModalVisible(false)}
        onSubmit={handleEditSubmit}
      />
      </Animated.View>

      <LoadingOverlay visible={updating} message="更新中…" />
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
  loaderLayer: {
    ...StyleSheet.absoluteFillObject,
    zIndex: 2,
    backgroundColor: colors.background,
    paddingTop: 52,
  },
  contentLayer: {
    flex: 1,
  },
  scroll: {
    flex: 1,
  },
  scrollContent: {
    paddingBottom: spacing.md,
  },
  heroWrap: {
    backgroundColor: colors.surface,
  },
  heroImage: {
    width: '100%',
    height: 300,
    backgroundColor: colors.surfaceLight,
  },
  mainCard: {
    backgroundColor: colors.surface,
    paddingHorizontal: spacing.md,
    paddingTop: spacing.md,
    paddingBottom: spacing.md,
    marginBottom: spacing.sm,
  },
  breadcrumb: {
    fontSize: typography.small,
    color: colors.textMuted,
    marginBottom: spacing.xs,
  },
  breadcrumbSep: {
    color: colors.border,
  },
  headline: {
    fontSize: typography.subtitle,
    fontWeight: '700',
    color: colors.text,
    lineHeight: 26,
    marginBottom: spacing.sm,
  },
  aiRow: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: spacing.sm,
    marginBottom: spacing.sm,
  },
  aiTag: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: 4,
    backgroundColor: colors.primaryMuted,
    paddingHorizontal: spacing.sm,
    paddingVertical: 3,
    borderRadius: radius.sm,
  },
  aiTagText: {
    fontSize: typography.small,
    fontWeight: '700',
    color: colors.primary,
  },
  aiHint: {
    flex: 1,
    fontSize: typography.small,
    color: colors.textMuted,
  },
  chipScroll: {
    gap: spacing.sm,
    paddingRight: spacing.md,
  },
  chip: {
    backgroundColor: colors.background,
    borderWidth: 1,
    borderColor: colors.border,
    paddingHorizontal: spacing.md,
    paddingVertical: 6,
    borderRadius: radius.sm,
  },
  chipText: {
    fontSize: typography.caption,
    color: colors.textSecondary,
    fontWeight: '500',
  },
  paramBlock: {
    marginBottom: spacing.sm,
  },
  paramHead: {
    flexDirection: 'row',
    alignItems: 'center',
    justifyContent: 'space-between',
    backgroundColor: colors.surface,
    paddingHorizontal: spacing.md,
    paddingTop: spacing.md,
    paddingBottom: spacing.sm,
    borderBottomWidth: StyleSheet.hairlineWidth,
    borderBottomColor: colors.border,
  },
  paramTitle: {
    fontSize: typography.body,
    fontWeight: '700',
    color: colors.text,
  },
  paramEdit: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: 2,
  },
  paramEditText: {
    fontSize: typography.caption,
    color: colors.primary,
    fontWeight: '600',
  },
  bottomBar: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: spacing.sm,
    paddingHorizontal: spacing.md,
    paddingVertical: spacing.sm,
    backgroundColor: colors.surface,
    borderTopWidth: StyleSheet.hairlineWidth,
    borderTopColor: colors.border,
  },
  bottomSecondary: {
    flex: 1,
    flexDirection: 'row',
    alignItems: 'center',
    justifyContent: 'center',
    gap: spacing.xs,
    minHeight: 44,
    borderRadius: radius.sm,
    backgroundColor: colors.background,
    borderWidth: 1,
    borderColor: colors.border,
  },
  bottomSecondaryText: {
    fontSize: typography.body,
    fontWeight: '600',
    color: colors.text,
  },
  bottomPrimary: {
    flex: 1.4,
    minHeight: 44,
    borderRadius: radius.sm,
    backgroundColor: colors.primary,
    alignItems: 'center',
    justifyContent: 'center',
  },
  bottomPrimaryText: {
    fontSize: typography.body,
    fontWeight: '700',
    color: colors.text,
  },
  pressed: {
    opacity: 0.9,
  },
  });
}
