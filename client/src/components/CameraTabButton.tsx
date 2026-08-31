import { Ionicons } from '@expo/vector-icons';
import type { BottomTabBarButtonProps } from '@react-navigation/bottom-tabs';
import { Pressable, StyleSheet, Text, View } from 'react-native';
import type { AppTheme } from '../contexts/ThemeContext';
import { useTheme } from '../contexts/ThemeContext';
import { shadows, spacing, typography } from '../constants/theme';
import { useThemedStyles } from '../hooks/useThemedStyles';

interface CameraTabButtonProps extends BottomTabBarButtonProps {
  onPressCamera: () => void;
}

/** 底部 Tab 中间凸起拍照按钮（扫描王风格） */
export function CameraTabButton({ onPressCamera, accessibilityState }: CameraTabButtonProps) {
  const { colors } = useTheme();
  const styles = useThemedStyles(createStyles);
  const focused = accessibilityState?.selected;

  return (
    <View style={styles.wrap}>
      <Pressable
        onPress={onPressCamera}
        style={({ pressed }) => [
          styles.button,
          focused && styles.buttonFocused,
          pressed && styles.buttonPressed,
        ]}
        accessibilityRole="button"
        accessibilityLabel="拍照识物"
      >
        <View style={styles.inner}>
          <Ionicons name="camera" size={28} color={colors.text} />
        </View>
      </Pressable>
      <Text style={styles.label}>拍照</Text>
    </View>
  );
}

function createStyles(theme: AppTheme) {
  const { colors } = theme;
  return StyleSheet.create({
    wrap: {
      flex: 1,
      alignItems: 'center',
      justifyContent: 'flex-end',
      paddingBottom: spacing.xs,
    },
    button: {
      top: -18,
      width: 64,
      height: 64,
      borderRadius: 32,
      backgroundColor: colors.primary,
      alignItems: 'center',
      justifyContent: 'center',
      borderWidth: 4,
      borderColor: colors.surface,
      ...shadows.cardElevated,
    },
    buttonFocused: {
      backgroundColor: colors.primaryDark,
    },
    buttonPressed: {
      opacity: 0.92,
      transform: [{ scale: 0.96 }],
    },
    inner: {
      alignItems: 'center',
      justifyContent: 'center',
    },
    label: {
      marginTop: spacing.xs,
      fontSize: typography.small,
      fontWeight: '600',
      color: colors.primary,
    },
  });
}
