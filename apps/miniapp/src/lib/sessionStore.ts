import Taro from '@tarojs/taro';
import type { LocalPickedFile } from './files';

export interface LocalDraftExam {
  sessionId: string;
  version: number;
  title: string;
  stageLabel: string;
  subjectLabel: string;
  textbookTitle: string;
  chaptersLabel: string;
  region: string;
  durationMinutes: number;
  difficultyLevel: 'easy' | 'medium' | 'hard' | 'custom';
  deliveryMode: 'separate' | 'inline';
  requirements: string;
  stylePreference: string;
  setupId?: string;
  pickedFiles: LocalPickedFile[];
  batchMode?: 'single' | 'multi';
}

const KEY = 'zhijuan.miniapp.draft_exam.v1';

export function defaultDraftExam(): LocalDraftExam {
  return {
    sessionId: '',
    version: 1,
    title: '2026年秋季九年级数学期中测试卷',
    stageLabel: '初中九年级',
    subjectLabel: '数学',
    textbookTitle: '人教版 数学 九年级上',
    chaptersLabel: '第21-23章',
    region: '通用（全国）',
    durationMinutes: 120,
    difficultyLevel: 'medium',
    deliveryMode: 'separate',
    requirements: '侧重二次函数与圆的综合应用，压轴题保持中等偏上区分度，控制计算量。',
    stylePreference: '注重几何直观与生活建模，避免偏题怪题。',
    pickedFiles: [],
    batchMode: 'single',
  };
}

export function readDraftExam(): LocalDraftExam {
  try {
    const raw = Taro.getStorageSync(KEY);
    if (raw && typeof raw === 'object') {
      return { ...defaultDraftExam(), ...(raw as Partial<LocalDraftExam>) };
    }
  } catch {
    // ignore
  }
  return defaultDraftExam();
}

export function saveDraftExam(patch: Partial<LocalDraftExam>): LocalDraftExam {
  const next = { ...readDraftExam(), ...patch };
  try {
    Taro.setStorageSync(KEY, next);
  } catch {
    // ignore
  }
  return next;
}
