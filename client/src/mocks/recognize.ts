import type { AttributeUpdatePayload, RecognizeResult } from '../types/recognize';
import { mockDelay } from './delay';

const TEMPLATES: Omit<RecognizeResult, 'taskId' | 'imageUrl'>[] = [
  {
    categoryL1: '服饰配饰',
    categoryL2: '运动鞋',
    brand: 'Nike',
    color: '白色',
    style: '低帮休闲',
    scene: '日常通勤 / 运动',
    spec: '38码',
    material: '网布+橡胶',
    confidence: 0.92,
  },
  {
    categoryL1: '电子产品',
    categoryL2: '耳机',
    brand: 'Sony',
    color: '黑色',
    style: '入耳式降噪',
    scene: '通勤 / 学习',
    spec: '蓝牙5.3',
    material: '塑料+硅胶',
    confidence: 0.88,
  },
  {
    categoryL1: '办公用品',
    categoryL2: '键盘',
    brand: 'Keychron',
    color: '灰色',
    style: '机械轴',
    scene: '办公 / 编程',
    spec: '87键',
    material: '铝合金',
    confidence: 0.9,
  },
];

const overrides = new Map<string, Partial<RecognizeResult>>();

export function taskSeed(taskId: string): number {
  let hash = 0;
  for (let i = 0; i < taskId.length; i++) {
    hash = (hash + taskId.charCodeAt(i)) % 997;
  }
  return hash % TEMPLATES.length;
}

export function generateTaskId(): string {
  return `task_${Date.now()}_${Math.random().toString(36).slice(2, 8)}`;
}

function buildRecognizeResult(taskId: string, imageUrl: string): RecognizeResult {
  const base = TEMPLATES[taskSeed(taskId)];
  const patch = overrides.get(taskId) ?? {};
  return {
    ...base,
    ...patch,
    taskId,
    imageUrl,
  };
}

export type RecognizePhase = 'parsing' | 'generating';

export async function mockRecognizeWithPolling(
  taskId: string,
  imageUrl: string,
  onPhase?: (phase: RecognizePhase) => void,
): Promise<RecognizeResult> {
  onPhase?.('parsing');
  await mockDelay(800);
  onPhase?.('generating');
  await mockDelay(600);
  return buildRecognizeResult(taskId, imageUrl);
}

export async function mockRecognize(
  taskId: string,
  imageUrl: string,
): Promise<RecognizeResult> {
  await mockDelay(1200);
  return buildRecognizeResult(taskId, imageUrl);
}

export async function mockUpdateAttributes(
  taskId: string,
  imageUrl: string,
  payload: AttributeUpdatePayload,
): Promise<RecognizeResult> {
  await mockDelay(800);
  const current = overrides.get(taskId) ?? {};
  overrides.set(taskId, { ...current, ...payload });
  return mockRecognize(taskId, imageUrl);
}
