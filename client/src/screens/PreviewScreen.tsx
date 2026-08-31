import { RouteProp, useNavigation, useRoute } from '@react-navigation/native';
import type { NativeStackNavigationProp } from '@react-navigation/native-stack';
import { useCallback, useEffect, useMemo, useState } from 'react';
import {
  ActivityIndicator,
  Alert,
  Pressable,
  StyleSheet,
  Text,
  View,
} from 'react-native';
import { SafeAreaView } from 'react-native-safe-area-context';
import { ErrorState } from '../components/ErrorState';
import { ImageRegionSelector } from '../components/ImageRegionSelector';
import { LoadingOverlay } from '../components/LoadingOverlay';
import { CaptureFlowHeaderRight } from '../components/CaptureFlowHomeButton';
import { HeaderTextButton, ScreenHeader } from '../components/ScreenHeader';
import type { AppTheme } from '../contexts/ThemeContext';
import { useTheme } from '../contexts/ThemeContext';
import { radius, spacing, typography } from '../constants/theme';
import { useThemedStyles } from '../hooks/useThemedStyles';
import type { RootStackParamList } from '../navigation/types';
import { getErrorMessage } from '../services/api';
import { uploadImage } from '../services/upload';
import {
  cropImageUri,
  displayRectToImageCrop,
  normalizeImageOrientation,
  type DisplayCropRect,
  type RegionChangeMeta,
} from '../utils/imageCrop';
import { compressImage } from '../utils/imageCompress';

type NavigationProp = NativeStackNavigationProp<RootStackParamList>;
type PreviewRouteProp = RouteProp<RootStackParamList, 'Preview'>;

function fitCanvasToImage(
  areaW: number,
  areaH: number,
  imageW: number,
  imageH: number,
): { width: number; height: number } | null {
  if (areaW <= 0 || areaH <= 0 || imageW <= 0 || imageH <= 0) return null;
  const ratio = imageW / imageH;
  let w = areaW;
  let h = w / ratio;
  if (h > areaH) {
    h = areaH;
    w = h * ratio;
  }
  return { width: Math.floor(w), height: Math.floor(h) };
}

export function PreviewScreen() {
  const { colors } = useTheme();
  const styles = useThemedStyles(createStyles);
  const navigation = useNavigation<NavigationProp>();
  const route = useRoute<PreviewRouteProp>();
  const { uri, source } = route.params;

  const [uploading, setUploading] = useState(false);
  const [compressing, setCompressing] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [displayRect, setDisplayRect] = useState<DisplayCropRect | null>(null);
  const [regionMeta, setRegionMeta] = useState<RegionChangeMeta | null>(null);
  const [fullImageNonce, setFullImageNonce] = useState(0);
  const [previewUri, setPreviewUri] = useState(uri);
  const [imageSize, setImageSize] = useState({ width: 0, height: 0 });
  const [preparing, setPreparing] = useState(true);
  const [bodySize, setBodySize] = useState({ width: 0, height: 0 });

  const busy = uploading || compressing || preparing;

  const canvasSize = useMemo(
    () => fitCanvasToImage(bodySize.width, bodySize.height, imageSize.width, imageSize.height),
    [bodySize, imageSize],
  );

  useEffect(() => {
    let cancelled = false;
    setPreparing(true);
    normalizeImageOrientation(uri)
      .then((n) => {
        if (!cancelled) {
          setPreviewUri(n.uri);
          setImageSize({ width: n.width, height: n.height });
        }
      })
      .catch(async () => {
        if (!cancelled) {
          setPreviewUri(uri);
          const { getImageSize } = await import('../utils/imageCrop');
          try {
            setImageSize(await getImageSize(uri));
          } catch {
            setImageSize({ width: 0, height: 0 });
          }
        }
      })
      .finally(() => {
        if (!cancelled) {
          setPreparing(false);
        }
      });
    return () => {
      cancelled = true;
    };
  }, [uri]);

  const handleRegionChange = useCallback(
    (rect: DisplayCropRect, meta: RegionChangeMeta) => {
      setDisplayRect(rect);
      setRegionMeta(meta);
    },
    [],
  );

  const handleRetake = useCallback(() => {
    if (source === 'camera') {
      navigation.goBack();
    } else {
      navigation.popToTop();
    }
  }, [navigation, source]);

  const runUpload = useCallback(async () => {
    if (!displayRect || !regionMeta || regionMeta.containerSize.width <= 0) {
      Alert.alert('请框选商品区域');
      return;
    }

    setError(null);
    setCompressing(true);

    try {
      if (imageSize.width <= 0 || imageSize.height <= 0) {
        throw new Error('无法读取图片尺寸');
      }
      const crop = displayRectToImageCrop(
        displayRect,
        regionMeta.containerSize,
        imageSize,
        regionMeta.imageBounds,
      );
      const croppedUri = await cropImageUri(previewUri, crop);
      const compressed = await compressImage(croppedUri);

      setCompressing(false);
      setUploading(true);

      const result = await uploadImage(compressed);
      const taskId = result.taskId;
      if (!taskId) {
        throw new Error('未获取任务 ID');
      }
      navigation.replace('RecognitionResult', {
        taskId,
        imageUri: compressed.uri,
      });
    } catch (err) {
      setError(getErrorMessage(err));
    } finally {
      setCompressing(false);
      setUploading(false);
    }
  }, [displayRect, regionMeta, navigation, previewUri, imageSize]);

  if (error && !uploading && !compressing) {
    return (
      <SafeAreaView style={styles.safe}>
        <ScreenHeader
          title="框选商品"
          onBack={() => navigation.goBack()}
          rightAction={<CaptureFlowHeaderRight />}
        />
        <ErrorState
          title="上传失败"
          message={error}
          onRetry={runUpload}
          onBack={handleRetake}
        />
      </SafeAreaView>
    );
  }

  return (
    <SafeAreaView style={styles.safe} edges={['left', 'right', 'bottom']}>
      <ScreenHeader
        title="框选商品"
        subtitle="拖动移动 · 四角/边缘缩放 · 空白处框选"
        onBack={() => navigation.goBack()}
        rightAction={
          <CaptureFlowHeaderRight>
            <HeaderTextButton
              label="全图"
              onPress={() => !busy && setFullImageNonce((n) => n + 1)}
            />
          </CaptureFlowHeaderRight>
        }
      />

      <View
        style={styles.body}
        onLayout={(e) => {
          const { width, height } = e.nativeEvent.layout;
          setBodySize({ width, height });
        }}
      >
        <View
          style={[
            styles.canvas,
            canvasSize
              ? { width: canvasSize.width, height: canvasSize.height }
              : styles.canvasFlex,
          ]}
        >
          {preparing ? (
            <View style={styles.loading}>
              <ActivityIndicator size="large" color={colors.primary} />
            </View>
          ) : (
            <ImageRegionSelector
              uri={previewUri}
              onRegionChange={handleRegionChange}
              fullImageNonce={fullImageNonce}
            />
          )}
        </View>
      </View>

      <View style={styles.bottomBar}>
        <Pressable
          onPress={handleRetake}
          disabled={busy}
          style={({ pressed }) => [
            styles.btnSecondary,
            busy && styles.btnDisabled,
            pressed && !busy && styles.pressed,
          ]}
        >
          <Text style={styles.btnSecondaryText}>
            {source === 'camera' ? '重拍' : '重选'}
          </Text>
        </Pressable>
        <Pressable
          onPress={runUpload}
          disabled={busy}
          style={({ pressed }) => [
            styles.btnPrimary,
            busy && styles.btnDisabled,
            pressed && !busy && styles.pressed,
          ]}
        >
          {uploading || compressing ? (
            <ActivityIndicator color={colors.text} />
          ) : (
            <Text style={styles.btnPrimaryText}>确认并识别</Text>
          )}
        </Pressable>
      </View>

      <LoadingOverlay
        visible={preparing || uploading || compressing}
        message={
          preparing ? '准备图片…' : compressing ? '处理中…' : '上传中…'
        }
      />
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
  body: {
    flex: 1,
    marginHorizontal: spacing.md,
    marginBottom: spacing.sm,
    justifyContent: 'center',
    alignItems: 'center',
  },
  canvas: {
    borderRadius: radius.md,
    overflow: 'hidden',
    backgroundColor: colors.surface,
    borderWidth: 1,
    borderColor: colors.border,
  },
  canvasFlex: {
    flex: 1,
    width: '100%',
    minHeight: 200,
  },
  loading: {
    flex: 1,
    minHeight: 200,
    alignItems: 'center',
    justifyContent: 'center',
  },
  bottomBar: {
    flexDirection: 'row',
    gap: spacing.sm,
    paddingHorizontal: spacing.md,
    paddingVertical: spacing.sm,
    backgroundColor: colors.surface,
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
    flex: 1.5,
    minHeight: 44,
    borderRadius: radius.sm,
    alignItems: 'center',
    justifyContent: 'center',
    backgroundColor: colors.primary,
  },
  btnPrimaryText: {
    fontSize: typography.body,
    fontWeight: '700',
    color: colors.text,
  },
  btnDisabled: {
    opacity: 0.55,
  },
  pressed: {
    opacity: 0.9,
  },
  });
}
