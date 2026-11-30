import { useCallback, useEffect, useRef, useState } from 'react';
import { api } from '../../lib/api';
import type { PaperListDraft, PaperListGroup, PaperListGroupPayload, PaperListResponse } from '../../types/paperList';

export function usePaperList(sessionId: string | undefined, enabled: boolean) {
  const [data, setData] = useState<PaperListResponse | null>(null);
  const [drawerOpen, setDrawerOpen] = useState(false);
  const [gradeModalOpen, setGradeModalOpen] = useState(false);
  const [editingGroup, setEditingGroup] = useState<PaperListGroup | null>(null);
  const [undoGroup, setUndoGroup] = useState<PaperListGroup | null>(null);
  const [feedback, setFeedback] = useState('');
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');
  const idempRef = useRef<{ sig: string; key: string } | null>(null);
  const undoTimer = useRef<number | null>(null);
  const toastTimer = useRef<number | null>(null);
  const draftGetterRef = useRef<(() => PaperListDraft | null) | null>(null);

  const showToast = useCallback((msg: string) => {
    setFeedback(msg);
    if (toastTimer.current) window.clearTimeout(toastTimer.current);
    if (msg) toastTimer.current = window.setTimeout(() => setFeedback(''), 4000);
  }, []);

  const refresh = useCallback(async () => {
    if (!sessionId || !enabled) { setData(null); return; }
    try {
      const resp = await api.getPaperList(sessionId);
      setData(resp);
    } catch { /* non-blocking on initial fetch */ }
  }, [sessionId, enabled]);

  useEffect(() => {
    setEditingGroup(null); setDrawerOpen(false); setGradeModalOpen(false);
    setUndoGroup(null); setError(''); setFeedback('');
    idempRef.current = null;
    void refresh();
  }, [sessionId, enabled, refresh]);

  const stableKey = (sig: string) => {
    if (idempRef.current?.sig !== sig) idempRef.current = { sig, key: crypto.randomUUID() };
    return idempRef.current.key;
  };

  const addGroup = useCallback(async (payload: PaperListGroupPayload) => {
    if (!sessionId || busy) return null;
    const key = stableKey(`add:${sessionId}:${JSON.stringify(payload)}`);
    setBusy(true); setError('');
    try {
      const res = await api.addPaperListGroup(sessionId, payload, key);
      idempRef.current = null;
      setData(res.paper_list);
      showToast(`已加入 ${res.group.paper_count} 张`);
      return res.group;
    } catch (e) {
      setError(e instanceof Error ? e.message : '加入试卷清单失败，请重试');
      return null;
    } finally { setBusy(false); }
  }, [sessionId, busy, showToast]);

  const bulkAddGroups = useCallback(async (groups: PaperListGroupPayload[]) => {
    if (!sessionId || busy || !groups.length) return false;
    const key = stableKey(`bulk:${sessionId}:${JSON.stringify(groups)}`);
    setBusy(true); setError('');
    try {
      const res = await api.bulkAddPaperListGroups(sessionId, groups, key);
      idempRef.current = null;
      setData(res.paper_list);
      const added = res.added_groups.reduce((s, g) => s + g.paper_count, 0);
      showToast(`已批量加入 ${res.added_groups.length} 组共 ${added} 张`);
      setGradeModalOpen(false);
      return true;
    } catch (e) {
      setError(e instanceof Error ? e.message : '按年级添加失败，请重试');
      return false;
    } finally { setBusy(false); }
  }, [sessionId, busy, showToast]);

  const updateGroup = useCallback(async (groupId: string, payload: PaperListGroupPayload) => {
    if (!sessionId || busy) return false;
    const key = stableKey(`upd:${sessionId}:${groupId}:${JSON.stringify(payload)}`);
    setBusy(true); setError('');
    try {
      const res = await api.updatePaperListGroup(sessionId, groupId, payload, key);
      idempRef.current = null;
      setData(res.paper_list);
      setEditingGroup(null);
      showToast(`已保存修改（当前组 ${res.group.paper_count} 张）`);
      return true;
    } catch (e) {
      setError(e instanceof Error ? e.message : '保存修改失败，请重试');
      return false;
    } finally { setBusy(false); }
  }, [sessionId, busy, showToast]);

  const deleteGroup = useCallback(async (groupId: string) => {
    if (!sessionId || busy) return false;
    setBusy(true); setError('');
    try {
      const res = await api.deletePaperListGroup(sessionId, groupId);
      setData(res.paper_list);
      if (editingGroup?.group_id === groupId) setEditingGroup(null);
      setUndoGroup(res.removed_group);
      if (undoTimer.current) window.clearTimeout(undoTimer.current);
      undoTimer.current = window.setTimeout(() => setUndoGroup(null), 8000);
      return true;
    } catch (e) {
      setError(e instanceof Error ? e.message : '移除分组失败');
      return false;
    } finally { setBusy(false); }
  }, [sessionId, busy, editingGroup?.group_id]);

  const undoDelete = useCallback(async () => {
    if (!undoGroup || !sessionId || busy) return;
    const target = undoGroup;
    setUndoGroup(null);
    await addGroup({
      mode: target.mode, paper_count: target.paper_count, title: target.title,
      curriculum_selection: target.curriculum_selection, unit_node_ids: target.unit_node_ids,
      unit_summaries: target.unit_summaries, reference_file: target.reference_file,
      attachments: target.attachments, prompt_text: target.prompt_text, group_settings: target.group_settings,
    });
  }, [undoGroup, sessionId, busy, addGroup]);

  const saveDraft = useCallback(async (draft: PaperListDraft | null) => {
    if (!sessionId) return;
    try {
      const res = await api.savePaperListDraft(sessionId, draft);
      setData(res.paper_list);
    } catch { /* non-blocking draft save */ }
  }, [sessionId]);

  const clearEditing = useCallback(() => setEditingGroup(null), []);

  return {
    data, groups: data?.groups || [], totalPapers: data?.total_papers || 0,
    maxPapers: data?.max_papers || 12, remainingPapers: data?.remaining_papers ?? 12,
    draftForm: data?.draft_form || null,
    drawerOpen, openDrawer: () => setDrawerOpen(true), closeDrawer: () => setDrawerOpen(false),
    gradeModalOpen, openGradeModal: () => setGradeModalOpen(true), closeGradeModal: () => setGradeModalOpen(false),
    editingGroup, startEdit: (g: PaperListGroup) => { setEditingGroup(g); setDrawerOpen(false); },
    cancelEdit: clearEditing, undoGroup, undoDelete, feedback, clearFeedback: () => setFeedback(''),
    busy, error, clearError: () => setError(''),
    getUnsavedDraft: () => draftGetterRef.current?.() || null,
    setDraftGetter: (fn: (() => PaperListDraft | null) | null) => { draftGetterRef.current = fn; },
    addGroup, bulkAddGroups, updateGroup, deleteGroup, saveDraft, refresh,
  };
}

export type PaperListController = ReturnType<typeof usePaperList>;
