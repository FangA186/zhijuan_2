import type { WorkbenchSnapshot } from '../../types/conversation';
import type { PaperListDraft, PaperListGroup, PaperListGroupPayload, PaperListMode } from '../../types/paperList';
import { flattenPrimaryUnits } from './batchDraftHelpers';

export function unitSummariesFromSnapshot(snapshot: WorkbenchSnapshot) {
  return flattenPrimaryUnits(snapshot.curriculum_selection).map(u => ({
    node_id: u.scope_node_ids[0] || u.node_id || '',
    title: u.title,
  })).filter(u => u.node_id);
}

export function currentFormPaperCount(
  snapshot: WorkbenchSnapshot, mode: PaperListMode, parallelCount: number,
): number {
  if (mode === 'single') return 1;
  if (mode === 'parallel') return Math.max(2, parallelCount);
  const units = unitSummariesFromSnapshot(snapshot);
  return units.length;
}

export function formHasAnyInput(
  snapshot: WorkbenchSnapshot,
  mode: PaperListMode,
  text: string,
  files: File[],
): boolean {
  const hasBooks = (snapshot.curriculum_selection?.textbooks?.length || 0) > 0;
  const hasFiles = files.length > 0 || snapshot.files.some(f => f.kind === 'original');
  return hasBooks || hasFiles || text.trim().length > 0 || mode !== 'single';
}

export function formIsCompleteForGroup(
  snapshot: WorkbenchSnapshot,
  mode: PaperListMode,
  text: string,
  files: File[],
): { ok: true } | { ok: false; reason: string } {
  const books = snapshot.curriculum_selection?.textbooks || [];
  if (mode === 'unit_series') {
    if (!books.length) return { ok: false, reason: '分单元出卷请先点击「教材」卡选择教材与单元范围' };
    if (!unitSummariesFromSnapshot(snapshot).length) return { ok: false, reason: '请至少勾选 1 个章节或单元' };
    return { ok: true };
  }
  const hasFiles = files.length > 0 || snapshot.files.some(f => f.kind === 'original');
  if (!books.length && !hasFiles && !text.trim()) {
    return { ok: false, reason: '请先选择教材、参考卷或填写命题要求' };
  }
  return { ok: true };
}

export function buildGroupPayloadFromForm(
  snapshot: WorkbenchSnapshot,
  mode: PaperListMode,
  parallelCount: number,
  text: string,
  files: File[],
  editingGroup: PaperListGroup | null,
  resetForm: boolean,
  uploadPurposeForFile?: (f: File) => string,
): PaperListGroupPayload {
  const sel = snapshot.curriculum_selection || null;
  const units = unitSummariesFromSnapshot(snapshot);
  const originals = snapshot.files.filter(f => f.kind === 'original');
  const tpl = [...originals].reverse().find(f => f.source_purpose !== 'supplementary');
  const pendingTpl = files.find(f => uploadPurposeForFile ? uploadPurposeForFile(f) === 'template' : !/补充|附件/.test(f.name));
  const ref = tpl ? { id: tpl.id, name: tpl.name, template_id: tpl.template_id }
    : pendingTpl ? { name: pendingTpl.name } : editingGroup?.reference_file || null;
  const atts = [
    ...originals.filter(f => f.source_purpose === 'supplementary').map(f => ({ id: f.id, name: f.name })),
    ...files.filter(f => f !== pendingTpl).map(f => ({ name: f.name })),
  ];
  const books = sel?.textbooks || [];
  const defaultTitle = books.length > 1
    ? `${books[0].title} 等 ${books.length} 本合考`.slice(0, 100)
    : books[0]?.title || ref?.name || null;
  return {
    mode,
    paper_count: mode === 'parallel' ? parallelCount : mode === 'unit_series' ? Math.max(1, units.length) : 1,
    title: editingGroup?.title || defaultTitle,
    curriculum_selection: sel,
    unit_node_ids: units.map(u => u.node_id),
    unit_summaries: units,
    reference_file: ref,
    attachments: atts,
    prompt_text: text.trim(),
    group_settings: editingGroup?.group_settings || {},
    reset_form: resetForm,
  };
}

export function buildDraftFromForm(
  snapshot: WorkbenchSnapshot, mode: PaperListMode, parallelCount: number, text: string,
): PaperListDraft {
  return {
    mode,
    paper_count: mode === 'parallel' ? parallelCount : 1,
    curriculum_selection: snapshot.curriculum_selection || null,
    unit_node_ids: unitSummariesFromSnapshot(snapshot).map(u => u.node_id),
    prompt_text: text,
  };
}
