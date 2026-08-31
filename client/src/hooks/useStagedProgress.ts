import { useCallback, useEffect, useRef, useState } from 'react';

export interface StagedProgressStage {
  key: string;
  label: string;
  hint: string;
  /** 该步骤停留时长（毫秒），未设则用 minDwellMs */
  dwellMs?: number;
}

export interface UseStagedProgressOptions {
  stages: readonly StagedProgressStage[];
  active: boolean;
  minDwellMs?: number;
  fastCompleteMs?: number;
  onFinished?: () => void;
}

export interface StagedProgressState {
  activeIndex: number;
  completedCount: number;
  currentLabel: string;
  currentHint: string;
  waitingOnLastStage: boolean;
  allComplete: boolean;
}

const DEFAULT_MIN_DWELL_MS = 600;
const DEFAULT_FAST_COMPLETE_MS = 150;

export function useStagedProgress({
  stages,
  active,
  minDwellMs = DEFAULT_MIN_DWELL_MS,
  fastCompleteMs = DEFAULT_FAST_COMPLETE_MS,
  onFinished,
}: UseStagedProgressOptions): StagedProgressState {
  const stageCount = stages.length;
  const lastIndex = Math.max(0, stageCount - 1);

  const [activeIndex, setActiveIndex] = useState(0);
  const [completedCount, setCompletedCount] = useState(0);
  const [waitingOnLastStage, setWaitingOnLastStage] = useState(false);
  const [allComplete, setAllComplete] = useState(false);

  const timerRef = useRef<ReturnType<typeof setTimeout> | null>(null);
  const activeIndexRef = useRef(0);
  const finishHandledRef = useRef(false);
  const onFinishedRef = useRef(onFinished);

  activeIndexRef.current = activeIndex;
  onFinishedRef.current = onFinished;

  const clearTimer = useCallback(() => {
    if (timerRef.current !== null) {
      clearTimeout(timerRef.current);
      timerRef.current = null;
    }
  }, []);

  const markAllComplete = useCallback(() => {
    if (finishHandledRef.current) return;
    finishHandledRef.current = true;
    setActiveIndex(lastIndex);
    setCompletedCount(stageCount);
    setWaitingOnLastStage(false);
    setAllComplete(true);
    onFinishedRef.current?.();
  }, [lastIndex, stageCount]);

  const schedule = useCallback(
    (delayMs: number, fn: () => void) => {
      clearTimer();
      timerRef.current = setTimeout(fn, delayMs);
    },
    [clearTimer],
  );

  const runFastComplete = useCallback(
    (fromIndex: number) => {
      if (fromIndex >= lastIndex) {
        markAllComplete();
        return;
      }

      const step = (idx: number) => {
        if (idx >= lastIndex) {
          markAllComplete();
          return;
        }
        const next = idx + 1;
        setActiveIndex(next);
        setCompletedCount(next);
        schedule(fastCompleteMs, () => step(next));
      };

      step(fromIndex);
    },
    [fastCompleteMs, lastIndex, markAllComplete, schedule],
  );

  const dwellForStage = useCallback(
    (index: number) => stages[index]?.dwellMs ?? minDwellMs,
    [stages, minDwellMs],
  );

  const runNormalAdvance = useCallback(() => {
    const idx = activeIndexRef.current;
    if (idx >= lastIndex) {
      setWaitingOnLastStage(true);
      return;
    }
    const next = idx + 1;
    setActiveIndex(next);
    setCompletedCount(next);
    activeIndexRef.current = next;
    if (next >= lastIndex) {
      setWaitingOnLastStage(true);
      return;
    }
    schedule(dwellForStage(next), runNormalAdvance);
  }, [dwellForStage, lastIndex, schedule]);

  // active=true：重置并按 minDwell 推进
  useEffect(() => {
    if (!active) return undefined;

    finishHandledRef.current = false;
    setActiveIndex(0);
    setCompletedCount(0);
    setWaitingOnLastStage(false);
    setAllComplete(false);
    activeIndexRef.current = 0;

    schedule(dwellForStage(0), runNormalAdvance);

    return clearTimer;
  }, [active, dwellForStage, runNormalAdvance, schedule, clearTimer]);

  // active=false：快速收尾
  useEffect(() => {
    if (active) return;

    clearTimer();
    if (finishHandledRef.current) return;

    runFastComplete(activeIndexRef.current);
  }, [active, clearTimer, runFastComplete]);

  useEffect(() => () => clearTimer(), [clearTimer]);

  const currentStage = stages[activeIndex] ?? stages[0];

  return {
    activeIndex,
    completedCount,
    currentLabel: currentStage?.label ?? '',
    currentHint:
      waitingOnLastStage && active ? '仍在处理中…' : currentStage?.hint ?? '',
    waitingOnLastStage: waitingOnLastStage && active,
    allComplete,
  };
}
