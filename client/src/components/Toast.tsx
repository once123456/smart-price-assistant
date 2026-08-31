import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useMemo,
  useState,
  type ReactNode,
} from 'react';
import { Animated, StyleSheet, Text, View } from 'react-native';
import type { AppTheme } from '../contexts/ThemeContext';
import { useTheme } from '../contexts/ThemeContext';
import { radius, spacing, typography } from '../constants/theme';
import { useThemedStyles } from '../hooks/useThemedStyles';
import {
  registerInAppNotificationHandler,
  unregisterInAppNotificationHandler,
} from '../services/notificationBridge';

type ToastType = 'success' | 'error' | 'info';

interface ToastState {
  message: string;
  type: ToastType;
  visible: boolean;
}

interface ToastContextValue {
  showToast: (message: string, type?: ToastType) => void;
}

const ToastContext = createContext<ToastContextValue | null>(null);

export function ToastProvider({ children }: { children: ReactNode }) {
  const { colors } = useTheme();
  const styles = useThemedStyles(createStyles);
  const [toast, setToast] = useState<ToastState>({
    message: '',
    type: 'info',
    visible: false,
  });

  const showToast = useCallback((message: string, type: ToastType = 'info') => {
    setToast({ message, type, visible: true });
    setTimeout(() => {
      setToast((prev) => ({ ...prev, visible: false }));
    }, 2500);
  }, []);

  useEffect(() => {
    registerInAppNotificationHandler((title, body) => {
      showToast(`${title}\n${body}`, 'info');
    });
    return () => unregisterInAppNotificationHandler();
  }, [showToast]);

  const value = useMemo(() => ({ showToast }), [showToast]);

  const bg =
    toast.type === 'success'
      ? colors.success
      : toast.type === 'error'
        ? colors.error
        : colors.surfaceLight;

  return (
    <ToastContext.Provider value={value}>
      {children}
      {toast.visible && (
        <View style={styles.wrapper} pointerEvents="none">
          <Animated.View style={[styles.toast, { backgroundColor: bg }]}>
            <Text style={styles.text}>{toast.message}</Text>
          </Animated.View>
        </View>
      )}
    </ToastContext.Provider>
  );
}

export function useToast(): ToastContextValue {
  const ctx = useContext(ToastContext);
  if (!ctx) {
    return { showToast: () => {} };
  }
  return ctx;
}

function createStyles(theme: AppTheme) {
  const { colors } = theme;
  return StyleSheet.create({
    wrapper: {
      position: 'absolute',
      bottom: 100,
      left: spacing.lg,
      right: spacing.lg,
      alignItems: 'center',
      zIndex: 9999,
    },
    toast: {
      paddingHorizontal: spacing.lg,
      paddingVertical: spacing.md,
      borderRadius: radius.md,
      maxWidth: '100%',
    },
    text: {
      color: colors.text,
      fontSize: typography.body,
      textAlign: 'center',
    },
  });
}
