export type ColorPalette = {
  background: string;
  surface: string;
  surfaceLight: string;
  primary: string;
  primaryDark: string;
  primaryMuted: string;
  primarySoft: string;
  primaryBorder: string;
  price: string;
  priceSoft: string;
  accent: string;
  star: string;
  text: string;
  textSecondary: string;
  textMuted: string;
  border: string;
  success: string;
  successMuted: string;
  successBorder: string;
  error: string;
  overlay: string;
};

export const darkColors: ColorPalette = {
  background: '#0c1018',
  surface: '#151b26',
  surfaceLight: '#232d3d',
  primary: '#2dd4bf',
  primaryDark: '#14b8a6',
  primaryMuted: 'rgba(45, 212, 191, 0.14)',
  primarySoft: 'rgba(45, 212, 191, 0.08)',
  primaryBorder: 'rgba(45, 212, 191, 0.32)',
  price: '#ff8a7a',
  priceSoft: 'rgba(255, 138, 122, 0.15)',
  accent: '#fbbf24',
  star: '#fbbf24',
  text: '#f1f5f9',
  textSecondary: '#94a3b8',
  textMuted: '#64748b',
  border: '#2d3a4f',
  success: '#34d399',
  successMuted: 'rgba(52, 211, 153, 0.14)',
  successBorder: 'rgba(52, 211, 153, 0.35)',
  error: '#f87171',
  overlay: 'rgba(12, 16, 24, 0.88)',
};

export const lightColors: ColorPalette = {
  background: '#f1f5f9',
  surface: '#ffffff',
  surfaceLight: '#e8edf3',
  primary: '#0d9488',
  primaryDark: '#0f766e',
  primaryMuted: 'rgba(13, 148, 136, 0.12)',
  primarySoft: 'rgba(13, 148, 136, 0.06)',
  primaryBorder: 'rgba(13, 148, 136, 0.28)',
  price: '#e11d48',
  priceSoft: 'rgba(225, 29, 72, 0.1)',
  accent: '#d97706',
  star: '#f59e0b',
  text: '#0f172a',
  textSecondary: '#475569',
  textMuted: '#94a3b8',
  border: '#e2e8f0',
  success: '#059669',
  successMuted: 'rgba(5, 150, 105, 0.1)',
  successBorder: 'rgba(5, 150, 105, 0.25)',
  error: '#dc2626',
  overlay: 'rgba(15, 23, 42, 0.45)',
};

export const rankColors = {
  dark: {
    gold: '#fbbf24',
    silver: '#94a3b8',
    bronze: '#d97706',
  },
  light: {
    gold: '#d97706',
    silver: '#64748b',
    bronze: '#b45309',
  },
};

export const heroAccent = {
  dark: '#1a3d38',
  light: '#ccfbf1',
};

/** @deprecated 请使用 useTheme().colors */
export const colors = darkColors;

export const spacing = {
  xs: 4,
  sm: 8,
  md: 16,
  lg: 24,
  xl: 32,
  xxl: 48,
};

export const typography = {
  title: 28,
  subtitle: 18,
  body: 16,
  caption: 14,
  small: 12,
};

export const radius = {
  sm: 8,
  md: 12,
  lg: 16,
  full: 999,
};

export const shadows = {
  card: {
    shadowColor: '#000',
    shadowOffset: { width: 0, height: 4 },
    shadowOpacity: 0.25,
    shadowRadius: 8,
    elevation: 6,
  },
  cardElevated: {
    shadowColor: '#000',
    shadowOffset: { width: 0, height: 8 },
    shadowOpacity: 0.35,
    shadowRadius: 12,
    elevation: 10,
  },
};

export const fontWeights = {
  medium: '500' as const,
  semibold: '600' as const,
  bold: '700' as const,
  extrabold: '800' as const,
};
