import { useCallback, useEffect, useRef, useState } from 'react';
import {
  Image,
  PanResponder,
  StyleSheet,
  View,
  type LayoutChangeEvent,
} from 'react-native';
import type { AppTheme } from '../contexts/ThemeContext';
import { radius } from '../constants/theme';
import { useThemedStyles } from '../hooks/useThemedStyles';
import {
  clampDisplayRectToBounds,
  fullImageRect,
  getContainedImageBounds,
  getImageSize,
  type DisplayCropRect,
  type ImageBounds,
  type RegionChangeMeta,
} from '../utils/imageCrop';

const MIN_SIZE = 56;
const CORNER_HIT = 48;
const CORNER_VIS = 22;
const EDGE_HIT = 28;

type DragMode =
  | 'move'
  | 'marquee'
  | 'tl'
  | 'tr'
  | 'bl'
  | 'br'
  | 't'
  | 'b'
  | 'l'
  | 'r';

interface ImageRegionSelectorProps {
  uri: string;
  onRegionChange: (rect: DisplayCropRect, meta: RegionChangeMeta) => void;
  /** 递增后选框恢复为整张可见图片 */
  fullImageNonce?: number;
}

function pointInRect(x: number, y: number, rect: DisplayCropRect): boolean {
  return (
    x >= rect.left &&
    x <= rect.left + rect.width &&
    y >= rect.top &&
    y <= rect.top + rect.height
  );
}

function pointInBounds(x: number, y: number, bounds: ImageBounds): boolean {
  return (
    x >= bounds.left &&
    x <= bounds.left + bounds.width &&
    y >= bounds.top &&
    y <= bounds.top + bounds.height
  );
}

function inCornerZone(
  x: number,
  y: number,
  cx: number,
  cy: number,
): boolean {
  return (
    x >= cx - CORNER_HIT / 2 &&
    x <= cx + CORNER_HIT / 2 &&
    y >= cy - CORNER_HIT / 2 &&
    y <= cy + CORNER_HIT / 2
  );
}

function hitTestHandle(x: number, y: number, rect: DisplayCropRect): DragMode | null {
  const { left, top, width, height } = rect;
  const right = left + width;
  const bottom = top + height;

  if (inCornerZone(x, y, left, top)) return 'tl';
  if (inCornerZone(x, y, right, top)) return 'tr';
  if (inCornerZone(x, y, left, bottom)) return 'bl';
  if (inCornerZone(x, y, right, bottom)) return 'br';

  const onTop =
    Math.abs(y - top) <= EDGE_HIT && x >= left + CORNER_HIT / 3 && x <= right - CORNER_HIT / 3;
  const onBottom =
    Math.abs(y - bottom) <= EDGE_HIT &&
    x >= left + CORNER_HIT / 3 &&
    x <= right - CORNER_HIT / 3;
  const onLeft =
    Math.abs(x - left) <= EDGE_HIT && y >= top + CORNER_HIT / 3 && y <= bottom - CORNER_HIT / 3;
  const onRight =
    Math.abs(x - right) <= EDGE_HIT &&
    y >= top + CORNER_HIT / 3 &&
    y <= bottom - CORNER_HIT / 3;

  if (onTop) return 't';
  if (onBottom) return 'b';
  if (onLeft) return 'l';
  if (onRight) return 'r';
  if (pointInRect(x, y, rect)) return 'move';
  return null;
}

function rectFromDragPoints(
  x1: number,
  y1: number,
  x2: number,
  y2: number,
): DisplayCropRect {
  const left = Math.min(x1, x2);
  const top = Math.min(y1, y2);
  return {
    left,
    top,
    width: Math.abs(x2 - x1),
    height: Math.abs(y2 - y1),
  };
}

function applyDrag(
  start: DisplayCropRect,
  dx: number,
  dy: number,
  mode: DragMode,
): DisplayCropRect {
  let { left, top, width, height } = start;

  switch (mode) {
    case 'move':
      return { left: start.left + dx, top: start.top + dy, width, height };
    case 'br':
      width = start.width + dx;
      height = start.height + dy;
      break;
    case 'bl':
      left = start.left + dx;
      width = start.width - dx;
      height = start.height + dy;
      break;
    case 'tr':
      top = start.top + dy;
      width = start.width + dx;
      height = start.height - dy;
      break;
    case 'tl':
      left = start.left + dx;
      top = start.top + dy;
      width = start.width - dx;
      height = start.height - dy;
      break;
    case 't':
      top = start.top + dy;
      height = start.height - dy;
      break;
    case 'b':
      height = start.height + dy;
      break;
    case 'l':
      left = start.left + dx;
      width = start.width - dx;
      break;
    case 'r':
      width = start.width + dx;
      break;
    default:
      break;
  }

  if (width < MIN_SIZE) {
    if (mode === 'tl' || mode === 'bl' || mode === 'l') {
      left = start.left + start.width - MIN_SIZE;
    }
    width = MIN_SIZE;
  }
  if (height < MIN_SIZE) {
    if (mode === 'tl' || mode === 'tr' || mode === 't') {
      top = start.top + start.height - MIN_SIZE;
    }
    height = MIN_SIZE;
  }

  return { left, top, width, height };
}

export function ImageRegionSelector({
  uri,
  onRegionChange,
  fullImageNonce = 0,
}: ImageRegionSelectorProps) {
  const styles = useThemedStyles(createStyles);
  const [ready, setReady] = useState(false);
  const [imageBounds, setImageBounds] = useState<ImageBounds>({
    left: 0,
    top: 0,
    width: 0,
    height: 0,
  });
  const [rect, setRect] = useState<DisplayCropRect>({
    left: 0,
    top: 0,
    width: 0,
    height: 0,
  });

  const rectRef = useRef(rect);
  const layoutRef = useRef({ width: 0, height: 0 });
  const imageBoundsRef = useRef<ImageBounds>({ left: 0, top: 0, width: 0, height: 0 });
  const initKeyRef = useRef('');
  const dragRef = useRef({
    mode: 'move' as DragMode,
    pageX: 0,
    pageY: 0,
    localX: 0,
    localY: 0,
    startRect: { left: 0, top: 0, width: 0, height: 0 },
  });
  const activeModeRef = useRef<DragMode | null>(null);

  rectRef.current = rect;
  const onRegionChangeRef = useRef(onRegionChange);
  onRegionChangeRef.current = onRegionChange;

  const emitChange = useCallback((next: DisplayCropRect) => {
    const bounds = imageBoundsRef.current;
    const clamped = clampDisplayRectToBounds(next, bounds, MIN_SIZE);
    rectRef.current = clamped;
    setRect(clamped);
    onRegionChangeRef.current(clamped, {
      containerSize: { ...layoutRef.current },
      imageBounds: { ...bounds },
    });
  }, []);

  const setupLayout = useCallback(
    async (containerW: number, containerH: number, forceReset = false) => {
      const key = `${uri}|${Math.round(containerW)}|${Math.round(containerH)}`;
      if (!forceReset && initKeyRef.current === key && imageBoundsRef.current.width > 0) {
        layoutRef.current = { width: containerW, height: containerH };
        return;
      }

      layoutRef.current = { width: containerW, height: containerH };
      try {
        const size = await getImageSize(uri);
        const bounds = getContainedImageBounds(
          containerW,
          containerH,
          size.width,
          size.height,
        );
        imageBoundsRef.current = bounds;
        setImageBounds(bounds);
        const isNewLayout = initKeyRef.current !== key;
        initKeyRef.current = key;
        if (forceReset || isNewLayout) {
          emitChange(fullImageRect(bounds));
        }
        setReady(true);
      } catch {
        setReady(false);
      }
    },
    [uri, emitChange],
  );

  const onLayout = (e: LayoutChangeEvent) => {
    const { width, height } = e.nativeEvent.layout;
    if (width > 0 && height > 0) {
      setupLayout(width, height);
    }
  };

  useEffect(() => {
    initKeyRef.current = '';
    setReady(false);
  }, [uri]);

  useEffect(() => {
    if (fullImageNonce > 0 && imageBoundsRef.current.width > 0) {
      emitChange(fullImageRect(imageBoundsRef.current));
    }
  }, [fullImageNonce, emitChange]);

  const panResponder = useRef(
    PanResponder.create({
      onStartShouldSetPanResponder: (evt) => {
        const { locationX, locationY } = evt.nativeEvent;
        const bounds = imageBoundsRef.current;
        const handle = hitTestHandle(locationX, locationY, rectRef.current);
        if (handle) return true;
        return pointInBounds(locationX, locationY, bounds);
      },
      onMoveShouldSetPanResponder: (_, g) =>
        Math.abs(g.dx) > 2 || Math.abs(g.dy) > 2,
      onPanResponderGrant: (evt) => {
        const { locationX, locationY, pageX, pageY } = evt.nativeEvent;
        const r = rectRef.current;
        let mode = hitTestHandle(locationX, locationY, r);
        if (!mode && pointInBounds(locationX, locationY, imageBoundsRef.current)) {
          mode = 'marquee';
        }
        activeModeRef.current = mode;
        dragRef.current = {
          mode: mode ?? 'move',
          pageX,
          pageY,
          localX: locationX,
          localY: locationY,
          startRect: { ...r },
        };
      },
      onPanResponderMove: (evt) => {
        const drag = dragRef.current;
        const mode = activeModeRef.current;
        if (!mode) return;

        if (mode === 'marquee') {
          const { locationX, locationY } = evt.nativeEvent;
          emitChange(
            rectFromDragPoints(drag.localX, drag.localY, locationX, locationY),
          );
          return;
        }

        const dx = evt.nativeEvent.pageX - drag.pageX;
        const dy = evt.nativeEvent.pageY - drag.pageY;
        emitChange(applyDrag(drag.startRect, dx, dy, mode));
      },
      onPanResponderRelease: () => {
        activeModeRef.current = null;
      },
      onPanResponderTerminate: () => {
        activeModeRef.current = null;
      },
      onPanResponderTerminationRequest: () => false,
    }),
  ).current;

  if (!ready) {
    return <View style={styles.wrap} onLayout={onLayout} />;
  }

  const hasBounds = imageBounds.width > 0 && imageBounds.height > 0;
  const half = CORNER_VIS / 2;

  return (
    <View style={styles.wrap} onLayout={onLayout}>
      {hasBounds ? (
        <Image
          source={{ uri }}
          style={{
            position: 'absolute',
            left: imageBounds.left,
            top: imageBounds.top,
            width: imageBounds.width,
            height: imageBounds.height,
          }}
          resizeMode="cover"
        />
      ) : null}
      <View style={styles.overlay} {...panResponder.panHandlers}>
        <View style={[styles.mask, { top: 0, left: 0, right: 0, height: rect.top }]} />
        <View
          style={[
            styles.mask,
            { top: rect.top + rect.height, left: 0, right: 0, bottom: 0 },
          ]}
        />
        <View
          style={[
            styles.mask,
            { top: rect.top, left: 0, width: rect.left, height: rect.height },
          ]}
        />
        <View
          style={[
            styles.mask,
            {
              top: rect.top,
              left: rect.left + rect.width,
              right: 0,
              height: rect.height,
            },
          ]}
        />

        <View
          pointerEvents="none"
          style={[
            styles.selection,
            {
              left: rect.left,
              top: rect.top,
              width: rect.width,
              height: rect.height,
            },
          ]}
        >
          <View style={[styles.corner, styles.cornerTL]} />
          <View style={[styles.corner, styles.cornerTR]} />
          <View style={[styles.corner, styles.cornerBL]} />
          <View style={[styles.corner, styles.cornerBR]} />

          <View style={[styles.handleDot, { left: -half, top: -half }]} />
          <View style={[styles.handleDot, { right: -half, top: -half }]} />
          <View style={[styles.handleDot, { left: -half, bottom: -half }]} />
          <View style={[styles.handleDot, { right: -half, bottom: -half }]} />

          <View
            style={[
              styles.handleEdge,
              { top: -3, left: '25%', width: '50%', height: 6 },
            ]}
          />
          <View
            style={[
              styles.handleEdge,
              { bottom: -3, left: '25%', width: '50%', height: 6 },
            ]}
          />
          <View
            style={[
              styles.handleEdge,
              { left: -3, top: '25%', width: 6, height: '50%' },
            ]}
          />
          <View
            style={[
              styles.handleEdge,
              { right: -3, top: '25%', width: 6, height: '50%' },
            ]}
          />
        </View>
      </View>
    </View>
  );
}

function createStyles(theme: AppTheme) {
  const { colors } = theme;
  return StyleSheet.create({
    wrap: {
      flex: 1,
      minHeight: 280,
    },
    overlay: {
      ...StyleSheet.absoluteFillObject,
    },
    mask: {
      position: 'absolute',
      backgroundColor: colors.overlay,
    },
    selection: {
      position: 'absolute',
      borderWidth: 2,
      borderColor: colors.primary,
      borderRadius: radius.sm,
      backgroundColor: 'transparent',
    },
    corner: {
      position: 'absolute',
      width: 18,
      height: 18,
      borderColor: colors.primary,
    },
    cornerTL: {
      top: -1,
      left: -1,
      borderTopWidth: 3,
      borderLeftWidth: 3,
      borderTopLeftRadius: radius.sm,
    },
    cornerTR: {
      top: -1,
      right: -1,
      borderTopWidth: 3,
      borderRightWidth: 3,
      borderTopRightRadius: radius.sm,
    },
    cornerBL: {
      bottom: -1,
      left: -1,
      borderBottomWidth: 3,
      borderLeftWidth: 3,
      borderBottomLeftRadius: radius.sm,
    },
    cornerBR: {
      bottom: -1,
      right: -1,
      borderBottomWidth: 3,
      borderRightWidth: 3,
      borderBottomRightRadius: radius.sm,
    },
    handleDot: {
      position: 'absolute',
      width: CORNER_VIS,
      height: CORNER_VIS,
      borderRadius: CORNER_VIS / 2,
      backgroundColor: '#fff',
      borderWidth: 2,
      borderColor: colors.primary,
      shadowColor: '#000',
      shadowOffset: { width: 0, height: 1 },
      shadowOpacity: 0.35,
      shadowRadius: 2,
      elevation: 3,
    },
    handleEdge: {
      position: 'absolute',
      backgroundColor: '#fff',
      borderRadius: 3,
      borderWidth: 1,
      borderColor: colors.primaryBorder,
    },
  });
}
