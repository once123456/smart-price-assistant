import { useMemo, useRef, useState } from 'react';
import {
  PanResponder,
  StyleSheet,
  Text,
  View,
  type LayoutChangeEvent,
} from 'react-native';
import type { AppTheme } from '../contexts/ThemeContext';
import { useTheme } from '../contexts/ThemeContext';
import { radius, spacing, typography } from '../constants/theme';
import { useThemedStyles } from '../hooks/useThemedStyles';
import type { PricePoint } from '../types/priceTrend';

interface PriceTrendChartProps {
  points: PricePoint[];
  height?: number;
}

interface PlotPoint {
  x: number;
  y: number;
  price: number;
  date: string;
  isLow: boolean;
}

const INFO_BAR_H = 36;
const CHART_HEIGHT = 200;
const PAD_LEFT = 44;
const PAD_RIGHT = spacing.sm;
const PAD_TOP = INFO_BAR_H + 6;
const PAD_BOTTOM = 22;
const DOT_SIZE = 5;
const ACTIVE_DOT_SIZE = 8;
const LINE_WIDTH = 2;
/** 每个日期标签占用的最小槽宽（含间距），用于计算可显示数量 */
const MIN_LABEL_SLOT = 26;

function parseMonthDay(dateStr: string): { month: number; day: number } | null {
  const iso = dateStr.match(/^(\d{4})-(\d{2})-(\d{2})/);
  if (iso) {
    return { month: parseInt(iso[2], 10), day: parseInt(iso[3], 10) };
  }
  const slash = dateStr.match(/^(\d{1,2})\/(\d{1,2})$/);
  if (slash) {
    return { month: parseInt(slash[1], 10), day: parseInt(slash[2], 10) };
  }
  const cn = dateStr.match(/^(\d{1,2})月(\d{1,2})[日号]?$/);
  if (cn) {
    return { month: parseInt(cn[1], 10), day: parseInt(cn[2], 10) };
  }
  return null;
}

/** 底部 X 轴：紧凑数字格式，如 6.4 表示 6 月 4 日 */
function formatAxisDate(dateStr: string): string {
  const md = parseMonthDay(dateStr);
  if (md) return `${md.month}.${md.day}`;
  return dateStr;
}

function formatChartDate(dateStr: string): string {
  const md = parseMonthDay(dateStr);
  if (md) return `${md.month}月${md.day}日`;
  return dateStr;
}

function maxLabelsForWidth(plotW: number, pointCount: number): number {
  const bySlot = Math.floor(plotW / MIN_LABEL_SLOT);
  return Math.max(2, Math.min(bySlot, pointCount));
}

/** 根据实际文字宽度选取尽可能多的标签，保证不重叠 */
function pickLabelPoints(
  displayPoints: PricePoint[],
  plotW: number,
): PricePoint[] {
  const MIN_GAP = 4;
  const CHAR_W = 5.5;
  const upper = maxLabelsForWidth(plotW, displayPoints.length);
  for (let count = upper; count >= 2; count--) {
    const sampled = sampleForChart(displayPoints, count);
    const totalTextW = sampled.reduce(
      (sum, p) => sum + formatAxisDate(p.date).length * CHAR_W,
      0,
    );
    if (totalTextW + (sampled.length - 1) * MIN_GAP <= plotW) {
      return sampled;
    }
  }
  return sampleForChart(displayPoints, 2);
}

function sampleForChart(points: PricePoint[], maxCount: number): PricePoint[] {
  if (points.length <= maxCount) return points;
  const step = Math.ceil(points.length / maxCount);
  const sampled = points.filter((_, i) => i % step === 0);
  const last = points[points.length - 1];
  if (sampled[sampled.length - 1]?.date !== last.date) {
    sampled.push(last);
  }
  return sampled;
}

function findNearestIndex(touchX: number, coords: PlotPoint[]): number {
  if (coords.length === 0) return 0;
  let best = 0;
  let bestDist = Infinity;
  coords.forEach((c, i) => {
    const d = Math.abs(c.x - touchX);
    if (d < bestDist) {
      bestDist = d;
      best = i;
    }
  });
  return best;
}

function LineSegment({
  x1,
  y1,
  x2,
  y2,
  color,
  opacity = 1,
}: {
  x1: number;
  y1: number;
  x2: number;
  y2: number;
  color: string;
  opacity?: number;
}) {
  const length = Math.hypot(x2 - x1, y2 - y1);
  if (length < 1) return null;
  const angle = (Math.atan2(y2 - y1, x2 - x1) * 180) / Math.PI;
  const cx = (x1 + x2) / 2;
  const cy = (y1 + y2) / 2;

  return (
    <View
      pointerEvents="none"
      style={[
        {
          position: 'absolute',
          zIndex: 2,
          left: cx - length / 2,
          top: cy - LINE_WIDTH / 2,
          width: length,
          height: LINE_WIDTH,
          backgroundColor: color,
          opacity,
          transform: [{ rotate: `${angle}deg` }],
        },
      ]}
    />
  );
}

export function PriceTrendChart({
  points,
  height = CHART_HEIGHT,
}: PriceTrendChartProps) {
  const { colors } = useTheme();
  const styles = useThemedStyles(createStyles);
  const [containerWidth, setContainerWidth] = useState(0);
  const [selectedIndex, setSelectedIndex] = useState<number | null>(null);
  const chartRef = useRef<{
    plotCoords: PlotPoint[];
    plotLeft: number;
    plotTop: number;
    plotW: number;
    plotH: number;
    containerWidth: number;
  } | null>(null);

  const onLayout = (e: LayoutChangeEvent) => {
    const w = e.nativeEvent.layout.width;
    if (w > 0 && Math.abs(w - containerWidth) > 1) {
      setContainerWidth(w);
    }
  };

  const chart = useMemo(() => {
    if (points.length === 0 || containerWidth <= 0) {
      return null;
    }

    const prices = points.map((p) => p.price);
    const minP = Math.min(...prices);
    const maxP = Math.max(...prices);
    const range = maxP - minP || 1;
    const plotW = containerWidth - PAD_LEFT - PAD_RIGHT;
    const plotH = height - PAD_TOP - PAD_BOTTOM;

    const displayPoints = sampleForChart(points, Math.min(points.length, 24));
    const labelPoints = pickLabelPoints(displayPoints, plotW);
    const count = displayPoints.length;

    const plotCoords: PlotPoint[] = displayPoints.map((p, i) => {
      const x =
        count === 1
          ? PAD_LEFT + plotW / 2
          : PAD_LEFT + (i / (count - 1)) * plotW;
      const y = PAD_TOP + plotH - ((p.price - minP) / range) * plotH;
      return {
        x,
        y,
        price: p.price,
        date: p.date,
        isLow: p.price === minP,
      };
    });

    return {
      plotCoords,
      labelPoints,
      minP,
      maxP,
      plotH,
      plotW,
      plotLeft: PAD_LEFT,
      plotTop: PAD_TOP,
      totalHeight: height,
    };
  }, [points, containerWidth, height]);

  chartRef.current = chart
    ? {
        plotCoords: chart.plotCoords,
        plotLeft: chart.plotLeft,
        plotTop: chart.plotTop,
        plotW: chart.plotW,
        plotH: chart.plotH,
        containerWidth,
      }
    : null;

  const pickIndexFromTouch = (locationX: number, locationY: number) => {
    const c = chartRef.current;
    if (!c || c.plotCoords.length === 0) return;
    const inPlot =
      locationX >= c.plotLeft &&
      locationX <= c.plotLeft + c.plotW &&
      locationY >= c.plotTop &&
      locationY <= c.plotTop + c.plotH;
    if (!inPlot) {
      setSelectedIndex(null);
      return;
    }
    setSelectedIndex(findNearestIndex(locationX, c.plotCoords));
  };

  const panResponder = useRef(
    PanResponder.create({
      onStartShouldSetPanResponder: () => true,
      onMoveShouldSetPanResponder: () => true,
      onPanResponderGrant: (evt) => {
        pickIndexFromTouch(
          evt.nativeEvent.locationX,
          evt.nativeEvent.locationY,
        );
      },
      onPanResponderMove: (evt) => {
        pickIndexFromTouch(
          evt.nativeEvent.locationX,
          evt.nativeEvent.locationY,
        );
      },
      onPanResponderTerminationRequest: () => false,
    }),
  ).current;

  const activePoint =
    chart && selectedIndex != null
      ? chart.plotCoords[selectedIndex] ?? null
      : null;

  const yTagTop =
    activePoint && chart
      ? Math.max(
          chart.plotTop + 2,
          Math.min(activePoint.y - 9, chart.plotTop + chart.plotH - 20),
        )
      : 0;

  return (
    <View style={styles.wrap} onLayout={onLayout}>
      {chart ? (
        <View
          style={[styles.chartBox, { height: chart.totalHeight }]}
          {...panResponder.panHandlers}
        >
          {/* 顶部信息条：不与折线区重叠 */}
          <View style={styles.infoBar} pointerEvents="none">
            {activePoint ? (
              <View style={styles.infoContent}>
                <Text style={styles.infoPrice}>¥{activePoint.price}</Text>
                <View style={styles.infoDivider} />
                <Text style={styles.infoDate}>{formatChartDate(activePoint.date)}</Text>
                {activePoint.isLow && (
                  <View style={styles.lowBadge}>
                    <Text style={styles.lowBadgeText}>历史最低</Text>
                  </View>
                )}
              </View>
            ) : (
              <Text style={styles.infoHint}>在图表区域滑动查看价格</Text>
            )}
          </View>

          {/* Y 轴刻度（仅绘图区高度） */}
          <View
            style={[
              styles.yLabels,
              { top: chart.plotTop, height: chart.plotH },
            ]}
            pointerEvents="none"
          >
            <Text style={styles.axisLabel}>¥{chart.maxP}</Text>
            <Text style={styles.axisLabel}>¥{chart.minP}</Text>
          </View>

          {/* 十字光标当前价（左侧，避让上下刻度） */}
          {activePoint && (
            <View
              pointerEvents="none"
              style={[styles.yCrossLabel, { top: yTagTop }]}
            >
              <Text style={styles.yCrossLabelText}>¥{activePoint.price}</Text>
            </View>
          )}

          {/* 绘图区 */}
          <View
            style={[
              styles.plot,
              {
                left: chart.plotLeft,
                top: chart.plotTop,
                width: chart.plotW,
                height: chart.plotH,
              },
            ]}
            pointerEvents="none"
          >
            <View style={[styles.gridLine, { top: 0 }]} />
            <View style={[styles.gridLine, { top: chart.plotH / 2 }]} />
            <View style={[styles.gridLine, { top: chart.plotH }]} />
          </View>

          {/* 折线 */}
          {chart.plotCoords.map((pt, i) => {
            if (i === 0) return null;
            const prev = chart.plotCoords[i - 1];
            const dimmed =
              selectedIndex != null &&
              selectedIndex !== i &&
              selectedIndex !== i - 1;
            return (
              <LineSegment
                key={`line-${i}`}
                x1={prev.x}
                y1={prev.y}
                x2={pt.x}
                y2={pt.y}
                color={dimmed ? colors.border : colors.primary}
                opacity={dimmed ? 0.45 : 1}
              />
            );
          })}

          {/* 十字线（仅在绘图区内，虚线样式用半透明细线） */}
          {activePoint && (
            <>
              <View
                pointerEvents="none"
                style={[
                  styles.crosshairV,
                  {
                    left: activePoint.x,
                    top: chart.plotTop,
                    height: chart.plotH,
                  },
                ]}
              />
              <View
                pointerEvents="none"
                style={[
                  styles.crosshairH,
                  {
                    top: activePoint.y,
                    left: chart.plotLeft,
                    width: chart.plotW,
                  },
                ]}
              />
            </>
          )}

          {/* 数据点（在十字线之上） */}
          {chart.plotCoords.map((pt, i) => {
            const isActive = selectedIndex === i;
            if (!isActive && selectedIndex != null) return null;
            const size = isActive ? ACTIVE_DOT_SIZE : DOT_SIZE;
            return (
              <View
                key={`dot-${pt.date}-${i}`}
                pointerEvents="none"
                style={[
                  styles.dot,
                  isActive && styles.dotActive,
                  {
                    left: pt.x - size / 2,
                    top: pt.y - size / 2,
                    width: size,
                    height: size,
                    borderRadius: size / 2,
                    backgroundColor: pt.isLow ? colors.success : colors.primary,
                  },
                ]}
              />
            );
          })}

          {/* 底部日期：等间距排列，紧凑数字格式 */}
          <View
            pointerEvents="none"
            style={[
              styles.dateLabelRow,
              {
                left: chart.plotLeft,
                width: chart.plotW,
                top: chart.totalHeight - PAD_BOTTOM + 2,
              },
            ]}
          >
            {chart.labelPoints.map((p, i) => {
              const idx = chart.plotCoords.findIndex((c) => c.date === p.date);
              const isActive = selectedIndex === idx;
              return (
                <Text
                  key={`label-${p.date}-${i}`}
                  style={[
                    styles.dateLabel,
                    isActive && styles.dateLabelActive,
                  ]}
                  numberOfLines={1}
                >
                  {formatAxisDate(p.date)}
                </Text>
              );
            })}
          </View>
        </View>
      ) : (
        <View style={[styles.empty, { height }]}>
          <Text style={styles.emptyText}>
            {containerWidth > 0 ? '暂无走势数据' : ' '}
          </Text>
        </View>
      )}
    </View>
  );
}

function createStyles(theme: AppTheme) {
  const { colors } = theme;
  return StyleSheet.create({
  wrap: {
    width: '100%',
    backgroundColor: colors.surface,
    borderRadius: radius.md,
    padding: spacing.sm,
    paddingLeft: spacing.xs,
    overflow: 'hidden',
  },
  chartBox: {
    width: '100%',
    position: 'relative',
  },
  infoBar: {
    position: 'absolute',
    top: 0,
    left: 0,
    right: 0,
    height: INFO_BAR_H,
    justifyContent: 'center',
    paddingHorizontal: spacing.sm,
    backgroundColor: colors.background,
    borderRadius: radius.sm,
    zIndex: 10,
  },
  infoContent: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: spacing.sm,
    flexWrap: 'wrap',
  },
  infoPrice: {
    fontSize: typography.subtitle,
    fontWeight: '800',
    color: colors.error,
  },
  infoDivider: {
    width: 1,
    height: 14,
    backgroundColor: colors.border,
  },
  infoDate: {
    fontSize: typography.caption,
    color: colors.text,
    fontWeight: '600',
  },
  lowBadge: {
    backgroundColor: 'rgba(34, 197, 94, 0.2)',
    paddingHorizontal: spacing.sm,
    paddingVertical: 2,
    borderRadius: radius.full,
  },
  lowBadgeText: {
    fontSize: typography.small,
    color: colors.success,
    fontWeight: '600',
  },
  infoHint: {
    fontSize: typography.small,
    color: colors.textMuted,
    textAlign: 'center',
  },
  yLabels: {
    position: 'absolute',
    left: 0,
    width: PAD_LEFT - 6,
    justifyContent: 'space-between',
    zIndex: 1,
  },
  axisLabel: {
    fontSize: 9,
    color: colors.textMuted,
  },
  yCrossLabel: {
    position: 'absolute',
    left: 2,
    width: PAD_LEFT - 8,
    zIndex: 8,
    backgroundColor: colors.primary,
    borderRadius: 4,
    paddingVertical: 2,
    paddingHorizontal: 4,
    alignItems: 'center',
  },
  yCrossLabelText: {
    fontSize: 9,
    fontWeight: '700',
    color: colors.text,
  },
  plot: {
    position: 'absolute',
    zIndex: 0,
  },
  gridLine: {
    position: 'absolute',
    left: 0,
    right: 0,
    height: StyleSheet.hairlineWidth,
    backgroundColor: colors.border,
    opacity: 0.6,
  },
  crosshairV: {
    position: 'absolute',
    width: 1,
    marginLeft: -0.5,
    backgroundColor: colors.primary,
    opacity: 0.5,
    zIndex: 3,
  },
  crosshairH: {
    position: 'absolute',
    height: 1,
    marginTop: -0.5,
    backgroundColor: colors.primary,
    opacity: 0.5,
    zIndex: 3,
  },
  dot: {
    position: 'absolute',
    borderWidth: 2,
    borderColor: colors.surface,
    zIndex: 6,
  },
  dotActive: {
    borderColor: colors.text,
    zIndex: 7,
  },
  dateLabelRow: {
    position: 'absolute',
    flexDirection: 'row',
    justifyContent: 'space-between',
    alignItems: 'center',
    zIndex: 1,
  },
  dateLabel: {
    fontSize: 9,
    color: colors.textMuted,
    textAlign: 'center',
    flexShrink: 0,
  },
  dateLabelActive: {
    color: colors.primary,
    fontWeight: '700',
    fontSize: 10,
  },
  empty: {
    alignItems: 'center',
    justifyContent: 'center',
  },
  emptyText: {
    color: colors.textMuted,
    fontSize: typography.body,
  },
  });
}
