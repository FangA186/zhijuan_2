import type { BatchMode, BatchPrefillSuggestion, BatchRowDraft } from '../../types/batchManifest';
import type { CurriculumSelection, SelectedDirectoryNode } from '../../types/curriculumSelection';

export interface BufferedBatchDraft { revision: number; mode: BatchMode; rows: BatchRowDraft[]; }

export function readBatchBuffer(key: string): BufferedBatchDraft | null {
  if (typeof sessionStorage === 'undefined') return null;
  try { return JSON.parse(sessionStorage.getItem(key) || 'null') as BufferedBatchDraft | null; } catch { return null; }
}

export function writeBatchBuffer(key: string, value: BufferedBatchDraft | null) {
  if (typeof sessionStorage === 'undefined') return;
  if (!value) sessionStorage.removeItem(key);
  else sessionStorage.setItem(key, JSON.stringify(value));
}

export function buildSwitchedModeRows(
  nextMode: BatchMode, currentRows: BatchRowDraft[], baseTitle: string, selection?: CurriculumSelection | null,
): BatchRowDraft[] {
  if (nextMode === 'unit_series') return defaultUnitRows(selection);
  return currentRows.length >= 2 ? currentRows.map((r, i) => ({
    ...r, variant_label: r.variant_label || String.fromCharCode(65 + i),
    scope_node_ids: [], scope_summary: '沿用公共教材范围',
    overrides: sanitizeParallelOverrides(r.overrides), validation_issues: [],
  })) : defaultParallelRows(baseTitle);
}

export function appendDraftRow(rows: BatchRowDraft[], mode: BatchMode, baseTitle: string): BatchRowDraft[] {
  const idx = rows.length;
  const label = mode === 'parallel_ab' ? String.fromCharCode(65 + idx) : null;
  const title = mode === 'parallel_ab' ? `${baseTitle.trim() || '新试卷'}（${label}卷）` : `第 ${idx + 1} 卷`;
  return [...rows, {
    row_id: null, title, variant_label: label, scope_node_ids: [],
    scope_summary: mode === 'parallel_ab' ? '沿用公共教材范围' : '', overrides: {}, validation_issues: [],
  }];
}

export function patchDraftRow(rows: BatchRowDraft[], index: number, patch: Partial<BatchRowDraft>): BatchRowDraft[] {
  return rows.map((row, idx) => idx === index ? { ...row, ...patch, validation_issues: [] } : {
    ...row, validation_issues: row.validation_issues.filter(i => i.code !== 'DUPLICATE_TITLE'),
  });
}

export function rowsFromPrefill(suggestion: BatchPrefillSuggestion): BatchRowDraft[] {
  return suggestion.rows.map(r => ({
    row_id: null, title: r.title, variant_label: r.variant_label,
    scope_node_ids: r.scope_node_ids, scope_summary: r.scope_summary,
    overrides: r.overrides, validation_issues: r.validation_issues,
  }));
}

export interface PrimaryUnitItem {
  node_id: string;
  title: string;
  selection: 'all' | 'partial';
  scope_node_ids: string[];
}

const PURPOSE_LABELS: Record<string, string> = {
  diagnosis: '诊断', formal: '正式考试', practice: '练习', review: '复习',
};

const DIFF_LABELS: Record<string, string> = {
  easy: '基础偏易', medium: '均衡适中', hard: '中等偏难', competition: '拔高竞赛', custom: '自定义难度',
};

function leafNodeIds(node: SelectedDirectoryNode): string[] {
  if (!node.children || node.children.length === 0) return [node.node_id];
  return node.children.flatMap(leafNodeIds);
}

export function flattenPrimaryUnits(selection?: CurriculumSelection | null): PrimaryUnitItem[] {
  const units = selection?.textbooks?.[0]?.selected_units || [];
  return units.map(unit => ({
    node_id: unit.node_id,
    title: unit.title,
    selection: unit.selection,
    scope_node_ids: unit.selection === 'all' ? [unit.node_id] : leafNodeIds(unit),
  }));
}

export function defaultParallelRows(baseTitle: string): BatchRowDraft[] {
  const root = baseTitle.trim() || '新试卷';
  return ['A', 'B'].map(label => ({
    row_id: null, title: `${root}（${label}卷）`, variant_label: label,
    scope_node_ids: [], scope_summary: '沿用公共教材范围', overrides: {}, validation_issues: [],
  }));
}

export function defaultUnitRows(selection?: CurriculumSelection | null): BatchRowDraft[] {
  return flattenPrimaryUnits(selection).map(unit => ({
    row_id: null,
    title: unit.title.endsWith('卷') ? unit.title : `${unit.title}练习卷`,
    variant_label: null,
    scope_node_ids: unit.scope_node_ids,
    scope_summary: unit.title,
    overrides: {},
    validation_issues: [],
  }));
}

export function syncRowsWithUnitToggle(
  unit: PrimaryUnitItem,
  checked: boolean,
  currentRows: BatchRowDraft[],
  orderedUnits: PrimaryUnitItem[],
): BatchRowDraft[] {
  const key = unit.scope_node_ids.join(',');
  const matches = (row: BatchRowDraft) => row.scope_node_ids.join(',') === key || row.scope_node_ids.includes(unit.node_id);
  if (!checked) return currentRows.filter(row => !matches(row));
  if (currentRows.some(matches)) return currentRows;
  const created: BatchRowDraft = {
    row_id: null,
    title: unit.title.endsWith('卷') ? unit.title : `${unit.title}练习卷`,
    variant_label: null,
    scope_node_ids: [...unit.scope_node_ids],
    scope_summary: unit.title,
    overrides: {},
    validation_issues: [],
  };
  const order = new Map(orderedUnits.map((u, idx) => [u.scope_node_ids.join(','), idx]));
  return [...currentRows, created].sort((a, b) => (order.get(a.scope_node_ids.join(',')) ?? 999) - (order.get(b.scope_node_ids.join(',')) ?? 999));
}

export function sanitizeParallelOverrides(overrides: Record<string, unknown>): Record<string, unknown> {
  const req = typeof overrides.row_requirements === 'string' ? overrides.row_requirements.trim() : '';
  return req ? { row_requirements: req } : {};
}

export function formatOverridesSummary(overrides: Record<string, unknown>): string {
  const parts: string[] = [];
  if (typeof overrides.row_requirements === 'string' && overrides.row_requirements.trim()) {
    parts.push(overrides.row_requirements.trim());
  }
  if (typeof overrides.target_total_score_x100 === 'number') {
    parts.push(`${overrides.target_total_score_x100 / 100} 分`);
  }
  if (typeof overrides.duration_minutes === 'number') {
    parts.push(`${overrides.duration_minutes} 分钟`);
  }
  if (typeof overrides.difficulty_level === 'string') {
    parts.push(DIFF_LABELS[overrides.difficulty_level] || overrides.difficulty_level);
  }
  if (typeof overrides.purpose === 'string') {
    parts.push(PURPOSE_LABELS[overrides.purpose] || overrides.purpose);
  }
  return parts.length ? parts.join(' · ') : '继承公共设置';
}

export function computeRowEffective(commonValues: Record<string, unknown>, row: BatchRowDraft): Record<string, unknown> {
  return { ...commonValues, ...row.overrides, title: row.title };
}

export function batchBlockingReasons(enabled: boolean, mode: BatchMode, rows: BatchRowDraft[]): string[] {
  if (!enabled) return [];
  const reasons: string[] = [];
  const minRows = mode === 'mixed_groups' ? 1 : 2;
  if (rows.length < minRows) reasons.push(mode === 'mixed_groups' ? '清单至少需要 1 张试卷' : '多卷至少需要 2 张试卷');
  if (rows.some(r => !r.title.trim())) reasons.push('请填写全部试卷名称');
  const seen = new Set<string>();
  for (const row of rows) {
    const t = row.title.trim();
    if (t && seen.has(t)) { reasons.push('同批试卷名称不能重复'); break; }
    seen.add(t);
  }
  if ((mode === 'unit_series' || mode === 'mixed_groups')
    && rows.some(r => (mode === 'unit_series' || r.group_mode === 'unit_series') && !r.scope_node_ids.length)) {
    reasons.push('请为每张单元卷选择范围');
  }
  const serverBlocking = rows.flatMap(r => r.validation_issues.filter(i => i.severity === 'blocking'));
  if (serverBlocking.length > 0) reasons.push(serverBlocking[0].message);
  return Array.from(new Set(reasons));
}
