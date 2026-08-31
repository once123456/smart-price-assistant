import {
  createContext,
  useContext,
  useMemo,
  type ReactNode,
} from 'react';
import { useColorScheme } from 'react-native';
import {
  darkColors,
  heroAccent,
  lightColors,
  rankColors,
  type ColorPalette,
} from '../constants/theme';

export type ThemeMode = 'light' | 'dark';

export interface AppTheme {
  mode: ThemeMode;
  isDark: boolean;
  colors: ColorPalette;
  rankColors: (typeof rankColors)['dark'];
  heroAccent: string;
}

const defaultTheme: AppTheme = {
  mode: 'dark',
  isDark: true,
  colors: darkColors,
  rankColors: rankColors.dark,
  heroAccent: heroAccent.dark,
};

const ThemeContext = createContext<AppTheme>(defaultTheme);

export function ThemeProvider({ children }: { children: ReactNode }) {
  const scheme = useColorScheme();
  const isDark = scheme !== 'light';

  const value = useMemo<AppTheme>(() => {
    if (isDark) {
      return {
        mode: 'dark',
        isDark: true,
        colors: darkColors,
        rankColors: rankColors.dark,
        heroAccent: heroAccent.dark,
      };
    }
    return {
      mode: 'light',
      isDark: false,
      colors: lightColors,
      rankColors: rankColors.light,
      heroAccent: heroAccent.light,
    };
  }, [isDark]);

  return (
    <ThemeContext.Provider value={value}>{children}</ThemeContext.Provider>
  );
}

export function useTheme(): AppTheme {
  return useContext(ThemeContext);
}
