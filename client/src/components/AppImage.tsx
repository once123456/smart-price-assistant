import { useState } from 'react';
import {
  Image,
  Pressable,
  StyleSheet,
  Text,
  View,
  type ImageProps,
  type ImageStyle,
  type StyleProp,
} from 'react-native';
import type { AppTheme } from '../contexts/ThemeContext';
import { radius, typography } from '../constants/theme';
import { useThemedStyles } from '../hooks/useThemedStyles';
import { getProductImageHeaders } from '../utils/productMedia';

interface AppImageProps extends Omit<ImageProps, 'source'> {
  uri: string;
  style?: StyleProp<ImageStyle>;
  fallbackLabel?: string;
}

export function AppImage({ uri, style, fallbackLabel = '图片', ...rest }: AppImageProps) {
  const styles = useThemedStyles(createStyles);
  const [failed, setFailed] = useState(false);
  const [retryKey, setRetryKey] = useState(0);
  const headers = getProductImageHeaders(uri);

  if (!uri || failed) {
    return (
      <View style={[styles.fallback, style]}>
        <Text style={styles.fallbackIcon}>🖼</Text>
        {failed && uri ? (
          <Pressable onPress={() => { setFailed(false); setRetryKey((k) => k + 1); }}>
            <Text style={styles.retry}>重试</Text>
          </Pressable>
        ) : (
          <Text style={styles.fallbackText}>—</Text>
        )}
      </View>
    );
  }

  return (
    <Image
      key={retryKey}
      source={{ uri, headers }}
      style={style}
      onError={() => setFailed(true)}
      {...rest}
    />
  );
}

function createStyles(theme: AppTheme) {
  const { colors } = theme;
  return StyleSheet.create({
    fallback: {
      backgroundColor: colors.surfaceLight,
      alignItems: 'center',
      justifyContent: 'center',
      borderRadius: radius.md,
    },
    fallbackIcon: {
      fontSize: 28,
      marginBottom: 4,
    },
    fallbackText: {
      fontSize: typography.small,
      color: colors.textMuted,
    },
    retry: {
      fontSize: typography.small,
      color: colors.primary,
      marginTop: 6,
    },
  });
}
