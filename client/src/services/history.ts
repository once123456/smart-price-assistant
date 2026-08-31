import AsyncStorage from '@react-native-async-storage/async-storage';
import type { HistoryRecord } from '../types/history';
import type { ProductAttributes, RecognizeResult } from '../types/recognize';
import type { SmartCard } from '../types/smartCard';
import { pickHistoryImageUri } from '../utils/recognitionImage';

const STORAGE_KEY = '@smart_price_history';
const MAX_RECORDS = 50;

export interface HistorySaveExtras {
  cards?: SmartCard[];
  bundleVersion?: number;
}

export async function getHistoryRecords(): Promise<HistoryRecord[]> {
  const raw = await AsyncStorage.getItem(STORAGE_KEY);
  if (!raw) return [];
  try {
    const list = JSON.parse(raw) as HistoryRecord[];
    return list.sort((a, b) => b.createdAt - a.createdAt);
  } catch {
    return [];
  }
}

export async function getHistoryRecordByTaskId(
  taskId: string,
): Promise<HistoryRecord | null> {
  const records = await getHistoryRecords();
  return records.find((r) => r.taskId === taskId) ?? null;
}

function buildSummary(result: RecognizeResult): string {
  const parts = [result.brand, result.categoryL2, result.color].filter(
    (s) => s && String(s).trim(),
  );
  return parts.length > 0 ? parts.join(' · ') : result.productTitle || '识物记录';
}

function extractAttributes(result: RecognizeResult): ProductAttributes {
  return {
    productTitle: result.productTitle,
    categoryL1: result.categoryL1,
    categoryL2: result.categoryL2,
    categoryL3: result.categoryL3,
    brand: result.brand,
    color: result.color,
    style: result.style,
    scene: result.scene,
    spec: result.spec,
    material: result.material,
    description: result.description,
  };
}

function normalizeRecognition(
  result: RecognizeResult,
  imageUri: string,
): RecognizeResult {
  return {
    ...result,
    taskId: result.taskId,
    imageUrl: (imageUri || '').trim() || result.imageUrl,
  };
}

async function persistRecords(records: HistoryRecord[]): Promise<void> {
  await AsyncStorage.setItem(
    STORAGE_KEY,
    JSON.stringify(records.slice(0, MAX_RECORDS)),
  );
}

export async function saveHistoryRecord(
  result: RecognizeResult,
  imageUri: string,
  extras?: HistorySaveExtras,
): Promise<void> {
  const records = await getHistoryRecords();
  const recognition = normalizeRecognition(result, imageUri);
  const record: HistoryRecord = {
    id: `hist_${result.taskId}`,
    taskId: result.taskId,
    imageUri: (imageUri || '').trim() || pickHistoryImageUri(recognition, ''),
    summary: buildSummary(recognition),
    attributes: extractAttributes(recognition),
    createdAt: Date.now(),
    recognition,
    cards: extras?.cards,
    bundleVersion: extras?.bundleVersion,
  };
  const filtered = records.filter((r) => r.taskId !== result.taskId);
  filtered.unshift(record);
  await persistRecords(filtered);
}

export async function updateHistoryRecognition(
  taskId: string,
  result: RecognizeResult,
  imageUri: string,
  extras?: HistorySaveExtras,
): Promise<void> {
  const records = await getHistoryRecords();
  const idx = records.findIndex((r) => r.taskId === taskId);
  const recognition = normalizeRecognition(result, imageUri);

  if (idx < 0) {
    await saveHistoryRecord(recognition, imageUri, extras);
    return;
  }

  const existing = records[idx];
  const nextImageUri =
    (imageUri || '').trim() || (existing.imageUri || '').trim() || pickHistoryImageUri(recognition, '');
  records[idx] = {
    ...existing,
    imageUri: nextImageUri,
    summary: buildSummary(recognition),
    attributes: extractAttributes(recognition),
    recognition,
    cards: extras?.cards ?? existing.cards,
    bundleVersion: extras?.bundleVersion ?? existing.bundleVersion,
  };
  await persistRecords(records);
}
