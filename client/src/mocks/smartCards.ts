import type { ProductAttributes } from '../types/recognize';
import type { SmartCard } from '../types/smartCard';
import { mockDelay } from './delay';
import { taskSeed } from './recognize';

const CARD_SETS: SmartCard[][] = [
  [
    {
      id: 'c1',
      title: '查看全网同款最低价',
      subtitle: '跨平台比价',
      icon: 'pricetag',
      action: { type: 'lowest_price' },
    },
    {
      id: 'c2',
      title: '仅展示官方旗舰店',
      subtitle: '正品保障',
      icon: 'shield-checkmark',
      action: { type: 'official_only' },
    },
    {
      id: 'c3',
      title: '相似风格好物推荐',
      subtitle: '同类爆款',
      icon: 'sparkles',
      action: { type: 'similar_style' },
    },
    {
      id: 'c4',
      title: '商品历史价格走势',
      subtitle: '近30天',
      icon: 'trending-up',
      action: { type: 'price_trend' },
    },
    {
      id: 'c5',
      title: '精准筛选：尺码/颜色',
      subtitle: '规格匹配',
      icon: 'options',
      action: { type: 'precise_filter' },
    },
    {
      id: 'c6',
      title: '高销量爆款优先',
      subtitle: '万人好评',
      icon: 'flame',
      action: { type: 'hot_sales' },
    },
  ],
  [
    {
      id: 'c1',
      title: '查看同款耳机低价',
      subtitle: '数码专场',
      icon: 'pricetag',
      action: { type: 'lowest_price' },
    },
    {
      id: 'c2',
      title: '品牌官方直营店',
      subtitle: 'Sony/BOSE',
      icon: 'shield-checkmark',
      action: { type: 'official_only' },
    },
    {
      id: 'c3',
      title: '降噪同类推荐',
      subtitle: '相似风格',
      icon: 'sparkles',
      action: { type: 'similar_style' },
    },
    {
      id: 'c4',
      title: '查询历史最低价',
      subtitle: '价格走势',
      icon: 'trending-up',
      action: { type: 'price_trend' },
    },
    {
      id: 'c5',
      title: '筛选颜色与规格',
      subtitle: '蓝牙版本',
      icon: 'options',
      action: { type: 'precise_filter' },
    },
    {
      id: 'c6',
      title: '销量榜优先展示',
      subtitle: '爆款耳机',
      icon: 'flame',
      action: { type: 'hot_sales' },
    },
  ],
  [
    {
      id: 'c1',
      title: '办公键盘全网低价',
      subtitle: '比价优选',
      icon: 'pricetag',
      action: { type: 'lowest_price' },
    },
    {
      id: 'c2',
      title: '官方旗舰店键盘',
      subtitle: '质保无忧',
      icon: 'shield-checkmark',
      action: { type: 'official_only' },
    },
    {
      id: 'c3',
      title: '机械轴相似推荐',
      subtitle: '程序员首选',
      icon: 'sparkles',
      action: { type: 'similar_style' },
    },
    {
      id: 'c4',
      title: '键盘价格走势',
      subtitle: '大促预警',
      icon: 'trending-up',
      action: { type: 'price_trend' },
    },
    {
      id: 'c5',
      title: '轴体/配列精准筛',
      subtitle: '87/104键',
      icon: 'options',
      action: { type: 'precise_filter' },
    },
    {
      id: 'c6',
      title: '高销量键盘优先',
      subtitle: '热销榜',
      icon: 'flame',
      action: { type: 'hot_sales' },
    },
  ],
];

export async function mockFetchSmartCards(
  taskId: string,
  attributes?: ProductAttributes,
): Promise<SmartCard[]> {
  await mockDelay(600);
  const set = CARD_SETS[taskSeed(taskId)] ?? CARD_SETS[0];
  if (!attributes?.brand) return set;
  return set.map((card) =>
    card.id === 'c2' && attributes.brand
      ? { ...card, subtitle: `${attributes.brand} 官方保障` }
      : card,
  );
}
