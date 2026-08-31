import { Ionicons } from '@expo/vector-icons';
import { useNavigation } from '@react-navigation/native';
import type { NativeStackNavigationProp } from '@react-navigation/native-stack';
import { CameraView, useCameraPermissions, type FlashMode } from 'expo-camera';
import { StatusBar } from 'expo-status-bar';
import { useCallback, useRef, useState } from 'react';
import {
  ActivityIndicator,
  Pressable,
  StyleSheet,
  Text,
  View,
} from 'react-native';
import { SafeAreaView } from 'react-native-safe-area-context';
import { CaptureFlowHomeButton } from '../components/CaptureFlowHomeButton';
import { ErrorState } from '../components/ErrorState';
import { PrimaryButton } from '../components/PrimaryButton';
import type { AppTheme } from '../contexts/ThemeContext';
import { radius, spacing, typography } from '../constants/theme';
import { useThemedStyles } from '../hooks/useThemedStyles';
import type { RootStackParamList } from '../navigation/types';
import { pickImageFromGallery } from '../utils/pickImageFromGallery';
import { showPermissionDeniedAlert } from '../utils/permissions';

type NavigationProp = NativeStackNavigationProp<RootStackParamList>;
type CameraFacing = 'back' | 'front';

const FLASH_SEQUENCE: FlashMode[] = ['off', 'auto', 'on'];

function flashIcon(mode: FlashMode): keyof typeof Ionicons.glyphMap {
  if (mode === 'on') return 'flash';
  if (mode === 'auto') return 'flash-outline';
  return 'flash-off-outline';
}

function flashLabel(mode: FlashMode): string {
  if (mode === 'on') return '开启';
  if (mode === 'auto') return '自动';
  return '关闭';
}

function GridOverlay() {
  return (
    <View style={gridStyles.wrap} pointerEvents="none">
      <View style={[gridStyles.line, gridStyles.v1]} />
      <View style={[gridStyles.line, gridStyles.v2]} />
      <View style={[gridStyles.line, gridStyles.h1]} />
      <View style={[gridStyles.line, gridStyles.h2]} />
    </View>
  );
}

function FocusFrame() {
  const size = 220;
  const corner = 18;
  const stroke = 2;

  const cornerStyle = (position: 'tl' | 'tr' | 'bl' | 'br') => {
    const base = {
      position: 'absolute' as const,
      width: corner,
      height: corner,
      borderColor: 'rgba(255, 255, 255, 0.88)',
    };
    switch (position) {
      case 'tl':
        return { ...base, top: 0, left: 0, borderTopWidth: stroke, borderLeftWidth: stroke };
      case 'tr':
        return { ...base, top: 0, right: 0, borderTopWidth: stroke, borderRightWidth: stroke };
      case 'bl':
        return { ...base, bottom: 0, left: 0, borderBottomWidth: stroke, borderLeftWidth: stroke };
      case 'br':
        return { ...base, bottom: 0, right: 0, borderBottomWidth: stroke, borderRightWidth: stroke };
    }
  };

  return (
    <View style={[frameStyles.wrap, { width: size, height: size }]} pointerEvents="none">
      <View style={cornerStyle('tl')} />
      <View style={cornerStyle('tr')} />
      <View style={cornerStyle('bl')} />
      <View style={cornerStyle('br')} />
    </View>
  );
}

const gridStyles = StyleSheet.create({
  wrap: {
    ...StyleSheet.absoluteFillObject,
  },
  line: {
    position: 'absolute',
    backgroundColor: 'rgba(255, 255, 255, 0.22)',
  },
  v1: {
    left: '33.33%',
    top: 0,
    bottom: 0,
    width: StyleSheet.hairlineWidth,
  },
  v2: {
    left: '66.66%',
    top: 0,
    bottom: 0,
    width: StyleSheet.hairlineWidth,
  },
  h1: {
    top: '33.33%',
    left: 0,
    right: 0,
    height: StyleSheet.hairlineWidth,
  },
  h2: {
    top: '66.66%',
    left: 0,
    right: 0,
    height: StyleSheet.hairlineWidth,
  },
});

const frameStyles = StyleSheet.create({
  wrap: {
    alignSelf: 'center',
  },
});

export function CameraScreen() {
  const styles = useThemedStyles(createStyles);
  const navigation = useNavigation<NavigationProp>();
  const cameraRef = useRef<CameraView>(null);
  const [permission, requestPermission] = useCameraPermissions();
  const [facing, setFacing] = useState<CameraFacing>('back');
  const [flash, setFlash] = useState<FlashMode>('auto');
  const [capturing, setCapturing] = useState(false);
  const [pickingGallery, setPickingGallery] = useState(false);

  const handleClose = useCallback(() => {
    navigation.goBack();
  }, [navigation]);

  const handleRequestPermission = useCallback(async () => {
    const result = await requestPermission();
    if (!result?.granted && !result?.canAskAgain) {
      showPermissionDeniedAlert('camera');
    }
  }, [requestPermission]);

  const cycleFlash = useCallback(() => {
    setFlash((current) => {
      const idx = FLASH_SEQUENCE.indexOf(current);
      return FLASH_SEQUENCE[(idx + 1) % FLASH_SEQUENCE.length];
    });
  }, []);

  const flipCamera = useCallback(() => {
    setFacing((current) => (current === 'back' ? 'front' : 'back'));
  }, []);

  const handleCapture = useCallback(async () => {
    if (!cameraRef.current || capturing) return;
    setCapturing(true);
    try {
      const photo = await cameraRef.current.takePictureAsync({
        quality: 1,
        skipProcessing: false,
      });
      if (photo?.uri) {
        navigation.navigate('Preview', {
          uri: photo.uri,
          source: 'camera',
        });
      }
    } finally {
      setCapturing(false);
    }
  }, [capturing, navigation]);

  const handleGallery = useCallback(async () => {
    if (pickingGallery) return;
    setPickingGallery(true);
    try {
      const uri = await pickImageFromGallery();
      if (uri) {
        navigation.navigate('Preview', {
          uri,
          source: 'gallery',
        });
      }
    } finally {
      setPickingGallery(false);
    }
  }, [navigation, pickingGallery]);

  if (!permission) {
    return (
      <View style={styles.centered}>
        <StatusBar style="light" />
        <ActivityIndicator size="large" color="#fff" />
        <Text style={styles.hintDark}>正在启动相机…</Text>
      </View>
    );
  }

  if (!permission.granted) {
    return (
      <SafeAreaView style={styles.permissionContainer}>
        <StatusBar style="light" />
        <View style={styles.permissionHero}>
          <View style={styles.permissionIconWrap}>
            <Ionicons name="camera-outline" size={40} color="#fff" />
          </View>
          <Text style={styles.permissionTitle}>需要相机权限</Text>
          <Text style={styles.permissionDesc}>
            允许访问相机以拍摄商品，或从相册选择图片进行识别。
          </Text>
        </View>
        <ErrorState
          title="无法打开相机"
          message="请在系统设置中允许访问相机，或使用相册导入"
          onRetry={
            permission.canAskAgain
              ? handleRequestPermission
              : () => showPermissionDeniedAlert('camera')
          }
          onBack={handleClose}
        />
        {permission.canAskAgain && (
          <View style={styles.permissionFooter}>
            <PrimaryButton
              title="允许访问相机"
              onPress={handleRequestPermission}
              style={styles.fullWidth}
            />
            <PrimaryButton
              title="从相册选择"
              onPress={handleGallery}
              variant="outline"
              loading={pickingGallery}
              style={styles.galleryFallback}
            />
          </View>
        )}
      </SafeAreaView>
    );
  }

  return (
    <View style={styles.container}>
      <StatusBar style="light" />
      <CameraView
        ref={cameraRef}
        style={styles.camera}
        facing={facing}
        flash={flash}
        mode="picture"
      />

      <View style={styles.overlay} pointerEvents="box-none">
        <GridOverlay />
        <View style={styles.topVignette} pointerEvents="none" />
        <View style={styles.bottomVignette} pointerEvents="none" />

        <SafeAreaView style={styles.safeArea} edges={['top', 'bottom']}>
          <View style={styles.topBar}>
            <Pressable
              onPress={handleClose}
              hitSlop={12}
              accessibilityRole="button"
              accessibilityLabel="关闭相机"
              style={({ pressed }) => [styles.iconBtn, pressed && styles.pressed]}
            >
              <Ionicons name="chevron-down" size={28} color="#fff" />
            </Pressable>

            <View style={styles.modePill}>
              <Text style={styles.modeText}>识物</Text>
            </View>

            <View style={styles.topRightActions}>
              <CaptureFlowHomeButton overlay />
              <Pressable
                onPress={cycleFlash}
                hitSlop={12}
                accessibilityRole="button"
                accessibilityLabel={`闪光灯${flashLabel(flash)}`}
                style={({ pressed }) => [styles.iconBtn, pressed && styles.pressed]}
              >
                <Ionicons name={flashIcon(flash)} size={22} color="#fff" />
                <Text style={styles.flashHint}>{flashLabel(flash)}</Text>
              </Pressable>
            </View>
          </View>

          <View style={styles.viewfinderArea} pointerEvents="none">
            <FocusFrame />
          </View>

          <View style={styles.bottomPanel}>
            <Text style={styles.captureHint}>将商品主体置于画面中央</Text>

            <View style={styles.controlRow}>
              <Pressable
                onPress={handleGallery}
                disabled={pickingGallery}
                accessibilityRole="button"
                accessibilityLabel="从相册选择"
                style={({ pressed }) => [styles.sideBtn, pressed && styles.pressed]}
              >
                <View style={styles.galleryThumb}>
                  {pickingGallery ? (
                    <ActivityIndicator size="small" color="#fff" />
                  ) : (
                    <Ionicons name="images" size={22} color="#fff" />
                  )}
                </View>
              </Pressable>

              <Pressable
                onPress={handleCapture}
                disabled={capturing}
                accessibilityRole="button"
                accessibilityLabel="拍摄"
                style={({ pressed }) => [
                  styles.shutterOuter,
                  capturing && styles.shutterBusy,
                  pressed && !capturing && styles.shutterPressed,
                ]}
              >
                <View style={[styles.shutterInner, capturing && styles.shutterInnerBusy]}>
                  {capturing ? (
                    <ActivityIndicator color="#111" size="small" />
                  ) : null}
                </View>
              </Pressable>

              <Pressable
                onPress={flipCamera}
                accessibilityRole="button"
                accessibilityLabel="切换前后摄像头"
                style={({ pressed }) => [styles.sideBtn, pressed && styles.pressed]}
              >
                <View style={styles.flipBtn}>
                  <Ionicons name="camera-reverse-outline" size={26} color="#fff" />
                </View>
              </Pressable>
            </View>
          </View>
        </SafeAreaView>
      </View>
    </View>
  );
}

function createStyles(_theme: AppTheme) {
  return StyleSheet.create({
    container: {
      flex: 1,
      backgroundColor: '#000',
    },
    camera: {
      flex: 1,
    },
    overlay: {
      ...StyleSheet.absoluteFillObject,
    },
    topVignette: {
      position: 'absolute',
      top: 0,
      left: 0,
      right: 0,
      height: 140,
      backgroundColor: 'rgba(0, 0, 0, 0.28)',
    },
    bottomVignette: {
      position: 'absolute',
      bottom: 0,
      left: 0,
      right: 0,
      height: 220,
      backgroundColor: 'rgba(0, 0, 0, 0.42)',
    },
    safeArea: {
      flex: 1,
      justifyContent: 'space-between',
    },
    topBar: {
      flexDirection: 'row',
      alignItems: 'flex-start',
      justifyContent: 'space-between',
      paddingHorizontal: spacing.md,
      paddingTop: spacing.xs,
    },
    topRightActions: {
      flexDirection: 'row',
      alignItems: 'flex-start',
      gap: spacing.xs,
    },
    iconBtn: {
      minWidth: 44,
      alignItems: 'center',
      justifyContent: 'center',
      paddingVertical: spacing.xs,
    },
    flashHint: {
      fontSize: 10,
      color: 'rgba(255, 255, 255, 0.75)',
      marginTop: 2,
      fontWeight: '600',
    },
    modePill: {
      paddingHorizontal: spacing.md,
      paddingVertical: 6,
      borderRadius: radius.full,
      backgroundColor: 'rgba(255, 255, 255, 0.18)',
      borderWidth: StyleSheet.hairlineWidth,
      borderColor: 'rgba(255, 255, 255, 0.35)',
    },
    modeText: {
      fontSize: typography.caption,
      fontWeight: '700',
      color: '#fff',
      letterSpacing: 0.3,
    },
    viewfinderArea: {
      flex: 1,
      alignItems: 'center',
      justifyContent: 'center',
    },
    bottomPanel: {
      paddingHorizontal: spacing.lg,
      paddingBottom: spacing.sm,
      gap: spacing.lg,
    },
    captureHint: {
      textAlign: 'center',
      fontSize: typography.small,
      color: 'rgba(255, 255, 255, 0.72)',
      fontWeight: '500',
      letterSpacing: 0.2,
    },
    controlRow: {
      flexDirection: 'row',
      alignItems: 'center',
      justifyContent: 'space-between',
    },
    sideBtn: {
      width: 56,
      height: 56,
      alignItems: 'center',
      justifyContent: 'center',
    },
    galleryThumb: {
      width: 48,
      height: 48,
      borderRadius: 10,
      backgroundColor: 'rgba(255, 255, 255, 0.12)',
      borderWidth: 2,
      borderColor: 'rgba(255, 255, 255, 0.85)',
      alignItems: 'center',
      justifyContent: 'center',
      overflow: 'hidden',
    },
    flipBtn: {
      width: 48,
      height: 48,
      borderRadius: 24,
      backgroundColor: 'rgba(0, 0, 0, 0.35)',
      borderWidth: 1,
      borderColor: 'rgba(255, 255, 255, 0.25)',
      alignItems: 'center',
      justifyContent: 'center',
    },
    shutterOuter: {
      width: 76,
      height: 76,
      borderRadius: 38,
      borderWidth: 4,
      borderColor: '#fff',
      alignItems: 'center',
      justifyContent: 'center',
      backgroundColor: 'transparent',
    },
    shutterInner: {
      width: 62,
      height: 62,
      borderRadius: 31,
      backgroundColor: '#fff',
    },
    shutterInnerBusy: {
      width: 54,
      height: 54,
      borderRadius: 27,
      backgroundColor: 'rgba(255, 255, 255, 0.92)',
      alignItems: 'center',
      justifyContent: 'center',
    },
    shutterBusy: {
      opacity: 0.85,
    },
    shutterPressed: {
      transform: [{ scale: 0.94 }],
    },
    pressed: {
      opacity: 0.75,
    },
    centered: {
      flex: 1,
      backgroundColor: '#000',
      alignItems: 'center',
      justifyContent: 'center',
      gap: spacing.md,
    },
    hintDark: {
      color: 'rgba(255, 255, 255, 0.7)',
      fontSize: typography.body,
    },
    permissionContainer: {
      flex: 1,
      backgroundColor: '#000',
    },
    permissionHero: {
      alignItems: 'center',
      paddingHorizontal: spacing.xl,
      paddingTop: spacing.xxl,
      paddingBottom: spacing.lg,
      gap: spacing.sm,
    },
    permissionIconWrap: {
      width: 80,
      height: 80,
      borderRadius: 40,
      backgroundColor: 'rgba(255, 255, 255, 0.1)',
      borderWidth: 1,
      borderColor: 'rgba(255, 255, 255, 0.2)',
      alignItems: 'center',
      justifyContent: 'center',
      marginBottom: spacing.sm,
    },
    permissionTitle: {
      fontSize: typography.subtitle,
      fontWeight: '800',
      color: '#fff',
      textAlign: 'center',
    },
    permissionDesc: {
      fontSize: typography.caption,
      color: 'rgba(255, 255, 255, 0.65)',
      textAlign: 'center',
      lineHeight: 20,
    },
    permissionFooter: {
      padding: spacing.lg,
      gap: spacing.md,
    },
    galleryFallback: {
      marginTop: 0,
    },
    fullWidth: {
      width: '100%',
    },
  });
}
