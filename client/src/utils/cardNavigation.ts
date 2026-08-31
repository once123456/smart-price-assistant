import type { NativeStackNavigationProp } from '@react-navigation/native-stack';
import type { ProductFilters } from '../types/filter';
import type { RootStackParamList } from '../navigation/types';
import type { ProductAttributes, RecognizeResult } from '../types/recognize';
import type { SmartCardAction } from '../types/smartCard';

export interface CardNavigationContext {
  taskId: string;
  result: RecognizeResult;
  onOpenPreciseFilter: () => void;
}

export function handleSmartCardAction(
  navigation: NativeStackNavigationProp<RootStackParamList>,
  action: SmartCardAction,
  ctx: CardNavigationContext,
  filters?: ProductFilters,
): void {
  const attributes: ProductAttributes = {
    categoryL1: ctx.result.categoryL1,
    categoryL2: ctx.result.categoryL2,
    brand: ctx.result.brand,
    color: ctx.result.color,
    style: ctx.result.style,
    scene: ctx.result.scene,
    spec: ctx.result.spec,
    material: ctx.result.material,
  };

  if (action.type === 'price_trend') {
    navigation.navigate('PriceTrend', {
      taskId: ctx.taskId,
      title: `${ctx.result.brand} ${ctx.result.categoryL2}`,
    });
    return;
  }

  if (action.type === 'precise_filter') {
    ctx.onOpenPreciseFilter();
    return;
  }

  navigation.navigate('ProductList', {
    taskId: ctx.taskId,
    cardAction: action,
    attributes,
    filters,
  });
}
