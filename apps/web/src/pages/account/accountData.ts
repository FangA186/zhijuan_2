import type { CreditLogEntry } from '../../lib/authSession';

export interface AccountPaperItem {
  id: string;
  title: string;
  meta: string;
  statusLabel: string;
  statusTone: 'done' | 'draft' | 'running';
  creditsCost: number;
  updatedAt: string;
  href: string;
  isSample?: boolean;
}

export interface AccountPptItem {
  id: string;
  topic: string;
  slideCount: number;
  subtitle: string;
  statusLabel: string;
  statusTone: 'done' | 'running' | 'failed';
  creditsCost: number;
  updatedAt: string;
  href: string;
  downloadUrl?: string;
  isSample?: boolean;
}

export const STAGE_LABELS: Record<'primary' | 'junior' | 'senior', string> = {
  primary: '小学学段',
  junior: '初中学段',
  senior: '高中学段',
};

export const SAMPLE_PAPERS: AccountPaperItem[] = [
  {
    id: 'sample-paper-1',
    title: '2026学年八年级上学期数学期中测评卷',
    meta: '初中数学 · 原模板保真 · 23 题 · 含教师答案与评分细则',
    statusLabel: '已定稿',
    statusTone: 'done',
    creditsCost: 10,
    updatedAt: '2026-11-24 16:40',
    href: '/',
    isSample: true,
  },
  {
    id: 'sample-paper-2',
    title: '高一英语必修一 Unit 3 平行 A/B 卷',
    meta: '高中英语 · 多卷批次 2 套 · 含结构化听力音频',
    statusLabel: '已定稿',
    statusTone: 'done',
    creditsCost: 12,
    updatedAt: '2026-11-22 10:15',
    href: '/',
    isSample: true,
  },
  {
    id: 'sample-paper-3',
    title: '小学五年级语文上册第四单元随堂练习',
    meta: '小学语文 · 原创初稿 · 16 题 · 支持随时预览与微调',
    statusLabel: '初稿可编辑',
    statusTone: 'draft',
    creditsCost: 6,
    updatedAt: '2026-11-21 19:05',
    href: '/',
    isSample: true,
  },
  {
    id: 'sample-paper-4',
    title: '九年级物理电路与欧姆定律专项诊断卷',
    meta: '初中物理 · 原模板保真 · 18 题 · 含配图与解析',
    statusLabel: '已定稿',
    statusTone: 'done',
    creditsCost: 10,
    updatedAt: '2026-11-18 14:22',
    href: '/',
    isSample: true,
  },
];

export const SAMPLE_PPTS: AccountPptItem[] = [
  {
    id: 'sample-ppt-1',
    topic: '人教版八年级数学：全等三角形判定复习课',
    slideCount: 12,
    subtitle: '含例题变式与课堂小结 · 可编辑 PPTX',
    statusLabel: '已完成',
    statusTone: 'done',
    creditsCost: 8,
    updatedAt: '2026-11-24 11:30',
    href: '/ppt',
    isSample: true,
  },
  {
    id: 'sample-ppt-2',
    topic: '高中语文《赤壁赋》意象与情感赏析',
    slideCount: 14,
    subtitle: '沿用上传教研模板 · 可编辑 PPTX',
    statusLabel: '已完成',
    statusTone: 'done',
    creditsCost: 8,
    updatedAt: '2026-11-21 15:18',
    href: '/ppt',
    isSample: true,
  },
  {
    id: 'sample-ppt-3',
    topic: '初三英语期中试卷讲评与高频错题拆解',
    slideCount: 10,
    subtitle: '结合试卷错题素材生成 · 可编辑 PPTX',
    statusLabel: '已完成',
    statusTone: 'done',
    creditsCost: 8,
    updatedAt: '2026-11-19 08:50',
    href: '/ppt',
    isSample: true,
  },
];

export const SAMPLE_USAGE_LOGS: CreditLogEntry[] = [
  {
    id: 'sample-log-1',
    title: '生成试卷初稿与答案解析',
    detail: '2026学年八年级上学期数学期中测评卷',
    delta: -10,
    createdAt: '2026-11-24 16:35',
  },
  {
    id: 'sample-log-2',
    title: '制作教学 PPT（12 页）',
    detail: '人教版八年级数学：全等三角形判定复习课',
    delta: -8,
    createdAt: '2026-11-24 11:28',
  },
  {
    id: 'sample-log-3',
    title: '多卷批次与听力音频合成',
    detail: '高一英语必修一 Unit 3 平行 A/B 卷',
    delta: -12,
    createdAt: '2026-11-22 10:12',
  },
];
