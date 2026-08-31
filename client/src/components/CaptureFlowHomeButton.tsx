import type { ReactNode } from 'react';
import { StyleSheet, View } from 'react-native';
import { spacing } from '../constants/theme';
import {
  useIsCaptureFlow,
  useNavigateToHomeFromCaptureFlow,
} from '../navigation/captureFlow';
import { HeaderIconButton } from './ScreenHeader';

interface CaptureFlowHomeButtonProps {
  overlay?: boolean;
}

export function CaptureFlowHomeButton({ overlay = false }: CaptureFlowHomeButtonProps) {
  const isCaptureFlow = useIsCaptureFlow();
  const goHome = useNavigateToHomeFromCaptureFlow();

  if (!isCaptureFlow) return null;

  return (
    <HeaderIconButton
      icon="home-outline"
      onPress={goHome}
      overlay={overlay}
      accessibilityLabel="回到主页"
    />
  );
}

interface CaptureFlowHeaderRightProps {
  children?: ReactNode;
}

export function CaptureFlowHeaderRight({ children }: CaptureFlowHeaderRightProps) {
  return (
    <View style={styles.row}>
      {children}
      <CaptureFlowHomeButton />
    </View>
  );
}

const styles = StyleSheet.create({
  row: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: spacing.xs,
  },
});
