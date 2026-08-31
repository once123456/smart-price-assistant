import { useCallback, useEffect, useState } from 'react';
import { USE_MOCK_API } from '../constants/config';
import { getErrorMessage } from '../services/api';
import {
  getHistoryRecordByTaskId,
  saveHistoryRecord,
} from '../services/history';
import {
  fetchMobileResult,
  runRecognitionFlow,
  USE_MOBILE_BFF,
} from '../services/mobileResult';
import { recognize } from '../services/recognize';
import type { RecognizePhase } from '../mocks/recognize';
import type { RecognizeResult } from '../types/recognize';
import type { SmartCard } from '../types/smartCard';
import { pickHistoryImageUri } from '../utils/recognitionImage';

const PHASE_MESSAGES: Record<RecognizePhase, string> = {
  parsing: '正在分析图像内容…',
  generating: '正在整理商品信息…',
};

/** 与 RECOGNITION_LOADING_STAGES 对齐，便于加载动画跟进真实阶段 */
export const RECOGNITION_PHASE_STAGE_INDEX: Record<RecognizePhase, number> = {
  parsing: 1,
  generating: 2,
};

export function useRecognition(taskId: string, imageUri: string) {
  const [result, setResult] = useState<RecognizeResult | null>(null);
  const [initialCards, setInitialCards] = useState<SmartCard[] | undefined>(
    undefined,
  );
  const [bundleVersion, setBundleVersion] = useState<number | undefined>(
    undefined,
  );
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [phase, setPhase] = useState<RecognizePhase | null>(null);
  const [statusMessage, setStatusMessage] = useState('');

  const applyFromBundle = useCallback(
    (
      recognition: RecognizeResult,
      cards?: SmartCard[],
      version?: number,
    ) => {
      setResult({
        ...recognition,
        taskId,
        imageUrl: imageUri || recognition.imageUrl,
      });
      setInitialCards(cards);
      setBundleVersion(version);
      setPhase(null);
      setStatusMessage('');
    },
    [taskId, imageUri],
  );

  const load = useCallback(async () => {
    setLoading(true);
    setError(null);
    setPhase(null);
    setStatusMessage('');

    try {
      const cached = await getHistoryRecordByTaskId(taskId);
      if (cached?.recognition) {
        const displayUri = pickHistoryImageUri(cached.recognition, cached.imageUri || imageUri);
        applyFromBundle(
          {
            ...cached.recognition,
            imageUrl: displayUri,
          },
          cached.cards,
          cached.bundleVersion,
        );
        return;
      }

      if (USE_MOBILE_BFF && !USE_MOCK_API) {
        try {
          const bundle = await fetchMobileResult(taskId);
          if (bundle?.recognition) {
            applyFromBundle(
              bundle.recognition,
              bundle.cards,
              bundle.version,
            );
            await saveHistoryRecord(bundle.recognition, imageUri, {
              cards: bundle.cards,
              bundleVersion: bundle.version,
            });
            return;
          }
        } catch {
          /* 服务端无缓存时走完整识别 */
        }
      }

      setPhase('parsing');
      setStatusMessage('识别中…');

      if (USE_MOBILE_BFF) {
        try {
          const bundle = await runRecognitionFlow(taskId, imageUri, (p) => {
            setPhase(p);
            setStatusMessage(PHASE_MESSAGES[p]);
          });
          applyFromBundle(
            bundle.recognition,
            bundle.cards,
            bundle.version,
          );
          await saveHistoryRecord(bundle.recognition, imageUri, {
            cards: bundle.cards,
            bundleVersion: bundle.version,
          });
          return;
        } catch {
          /* fallback 到旧 recognize */
        }
      }

      const data = await recognize(taskId, imageUri, (p) => {
        setPhase(p);
        setStatusMessage(PHASE_MESSAGES[p]);
      });
      applyFromBundle(data);
      await saveHistoryRecord(data, imageUri);
    } catch (err) {
      setError(getErrorMessage(err));
      setPhase(null);
    } finally {
      setLoading(false);
    }
  }, [taskId, imageUri, applyFromBundle]);

  useEffect(() => {
    load();
  }, [load]);

  const applyResult = useCallback((data: RecognizeResult) => {
    setResult(data);
  }, []);

  const applyBundle = useCallback(
    (recognition: RecognizeResult, cards?: SmartCard[], version?: number) => {
      setResult(recognition);
      if (cards) setInitialCards(cards);
      if (version != null) setBundleVersion(version);
    },
    [],
  );

  const refreshBundle = useCallback(async () => {
    if (!USE_MOBILE_BFF) return;
    const bundle = await fetchMobileResult(taskId);
    applyBundle(bundle.recognition, bundle.cards, bundle.version);
  }, [taskId, applyBundle]);

  return {
    result,
    loading,
    error,
    phase,
    statusMessage,
    reload: load,
    applyResult,
    applyBundle,
    refreshBundle,
    initialCards,
    bundleVersion,
  };
}
