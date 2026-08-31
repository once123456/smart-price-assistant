import { useMemo } from 'react';
import type { AppTheme } from '../contexts/ThemeContext';
import { useTheme } from '../contexts/ThemeContext';

export function useThemedStyles<T>(
  factory: (theme: AppTheme) => T,
  deps: readonly unknown[] = [],
): T {
  const theme = useTheme();
  return useMemo(
    () => factory(theme),
    // eslint-disable-next-line react-hooks/exhaustive-deps
    [theme.mode, ...deps],
  );
}
