import { Ionicons } from '@expo/vector-icons';
import { StyleSheet, Text, View } from 'react-native';
import type { AppTheme } from '../contexts/ThemeContext';
import { useTheme } from '../contexts/ThemeContext';
import { typography } from '../constants/theme';
import { useThemedStyles } from '../hooks/useThemedStyles';

interface StarRatingProps {
  rating?: number;
  reviewCount?: number;
  size?: number;
}

export function StarRating({ rating, reviewCount, size = 14 }: StarRatingProps) {
  const { colors } = useTheme();
  const styles = useThemedStyles(createStyles);

  if (rating == null) return null;
  const full = Math.floor(rating);
  const half = rating - full >= 0.5;
  const stars = Array.from({ length: 5 }, (_, i) => {
    if (i < full) return 'star' as const;
    if (i === full && half) return 'star-half' as const;
    return 'star-outline' as const;
  });

  return (
    <View style={styles.row}>
      <View style={styles.stars}>
        {stars.map((name, i) => (
          <Ionicons
            key={`${name}-${i}`}
            name={name}
            size={size}
            color={colors.star}
            style={styles.star}
          />
        ))}
      </View>
      {reviewCount != null && reviewCount > 0 && (
        <Text style={styles.count}>{formatCount(reviewCount)}</Text>
      )}
    </View>
  );
}

function formatCount(n: number): string {
  if (n >= 10000) return `${(n / 10000).toFixed(1)}万+`;
  if (n >= 1000) return `${(n / 1000).toFixed(1)}k+`;
  return String(n);
}

function createStyles(theme: AppTheme) {
  const { colors } = theme;
  return StyleSheet.create({
    row: {
      flexDirection: 'row',
      alignItems: 'center',
    },
    stars: {
      flexDirection: 'row',
    },
    star: {
      marginRight: 1,
    },
    count: {
      marginLeft: 4,
      fontSize: typography.small,
      color: colors.primary,
    },
  });
}
