import { useEffect, useRef } from 'react';
import { AppState, type AppStateStatus } from 'react-native';
import { runPriceAlertCheck } from '../services/priceAlertMonitor';

/** App 从后台回到前台时执行降价检查（带本地节流）。 */
export function usePriceAlertMonitor(): void {
  const appState = useRef(AppState.currentState);

  useEffect(() => {
    const sub = AppState.addEventListener('change', (next: AppStateStatus) => {
      if (
        appState.current.match(/inactive|background/) &&
        next === 'active'
      ) {
        void runPriceAlertCheck();
      }
      appState.current = next;
    });
    return () => sub.remove();
  }, []);
}
