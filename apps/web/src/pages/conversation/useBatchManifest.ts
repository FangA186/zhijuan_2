import { useCallback, useEffect, useRef, useState } from 'react';
import { api } from '../../lib/api';
import type { BatchManifestResponse, BatchMode, BatchRowDraft } from '../../types/batchManifest';
import type { WorkbenchSnapshot } from '../../types/conversation';
import type { PaperListGroup } from '../../types/paperList';
import {
  appendDraftRow, batchBlockingReasons, buildSwitchedModeRows, defaultParallelRows, defaultUnitRows,
  flattenPrimaryUnits, patchDraftRow, readBatchBuffer, rowsFromPrefill, syncRowsWithUnitToggle,
  writeBatchBuffer, type PrimaryUnitItem,
} from './batchDraftHelpers';
import { paperListDiffersFromManifest, paperListToManifest } from './paperListToManifest';

export function useBatchManifest(
  snapshot: WorkbenchSnapshot, draftEnabled: boolean, readOnly: boolean, onReload: () => Promise<void>,
  paperListGroups?: PaperListGroup[],
) {
  const sid = snapshot.session_id;
  const bufferKey = `workbench-batch-draft:${sid}`;
  const [server, setServer] = useState<BatchManifestResponse | null>(null);
  const [expanded, setExpanded] = useState(false);
  const [mode, setMode] = useState<BatchMode>('unit_series');
  const [rows, setRows] = useState<BatchRowDraft[]>([]);
  const [dirty, setDirty] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');
  const [prefillDismissed, setPrefillDismissed] = useState(false);
  const dirtyRef = useRef(false);
  const pendingRef = useRef<{ signature: string; key: string } | null>(null);
  const seqRef = useRef(0);
  const setDirtyFlag = (next: boolean) => { dirtyRef.current = next; setDirty(next); };

  const hydrateFromServer = useCallback((resp: BatchManifestResponse) => {
    setServer(resp);
    const rev = resp.manifest?.manifest_revision ?? 0;
    const buffered = readBatchBuffer(bufferKey);
    if (buffered && buffered.revision === rev && buffered.rows.length >= 2) {
      setExpanded(true); setMode(buffered.mode); setRows(buffered.rows); setDirtyFlag(true);
      return;
    }
    if (resp.enabled && resp.manifest) {
      setExpanded(true);
      setMode(resp.manifest.mode);
      setRows(resp.manifest.rows.map(r => ({
        row_id: r.row_id, group_id: r.group_id, group_mode: r.group_mode, title: r.title,
        variant_label: r.variant_label, scope_node_ids: r.scope_node_ids, scope_summary: r.scope_summary,
        curriculum_selection: r.curriculum_selection, reference_file: r.reference_file,
        overrides: r.overrides, validation_issues: r.validation_issues,
      })));
      setDirtyFlag(false);
    } else if (paperListGroups?.length) {
      const converted = paperListToManifest(paperListGroups);
      setExpanded(true); setMode(converted.mode); setRows(converted.rows); setDirtyFlag(false);
    } else {
      setExpanded(false); setRows([]); setDirtyFlag(false);
    }
  }, [bufferKey, paperListGroups]);

  const refresh = useCallback(async () => {
    if (!draftEnabled || !sid) { setServer(null); setExpanded(false); setRows([]); setDirtyFlag(false); return; }
    const token = ++seqRef.current;
    try {
      const resp = await api.getBatchManifest(sid);
      if (token === seqRef.current && !dirtyRef.current) hydrateFromServer(resp);
      else if (token === seqRef.current) setServer(resp);
    } catch { /* Keep non-blocking on initial fetch */ }
  }, [sid, draftEnabled, hydrateFromServer]);

  useEffect(() => { dirtyRef.current = false; setPrefillDismissed(false); setError(''); }, [sid]);
  useEffect(() => { void refresh(); }, [sid, snapshot.version, draftEnabled, refresh]);
  const plistSig = (paperListGroups || []).map(g => `${g.group_id}:${g.updated_at}`).join('|');
  useEffect(() => {
    if (!paperListGroups?.length || !server || dirtyRef.current) return;
    if (!server.enabled || (server.manifest && paperListDiffersFromManifest(paperListGroups, server.manifest.rows))) {
      const converted = paperListToManifest(paperListGroups);
      setExpanded(true); setMode(converted.mode); setRows(converted.rows);
      if (server.enabled) setDirtyFlag(true);
    }
  }, [plistSig]);

  const persistLocal = (nextMode: BatchMode, nextRows: BatchRowDraft[]) => {
    writeBatchBuffer(bufferKey, { revision: server?.manifest?.manifest_revision ?? 0, mode: nextMode, rows: nextRows });
    setDirtyFlag(true);
    setError('');
  };

  const expand = (baseTitle: string, initialMode?: BatchMode) => {
    if (readOnly || busy) return;
    const unitList = flattenPrimaryUnits(snapshot.curriculum_selection);
    const chosen: BatchMode = initialMode || (unitList.length >= 2 ? 'unit_series' : 'parallel_ab');
    const initialRows = chosen === 'parallel_ab' || unitList.length < 2
      ? defaultParallelRows(baseTitle) : defaultUnitRows(snapshot.curriculum_selection);
    setExpanded(true); setMode(chosen); setRows(initialRows);
    persistLocal(chosen, initialRows);
  };

  const switchMode = (nextMode: BatchMode, baseTitle: string) => {
    if (readOnly || busy || nextMode === mode) return;
    const nextRows = buildSwitchedModeRows(nextMode, rows, baseTitle, snapshot.curriculum_selection);
    setMode(nextMode); setRows(nextRows);
    persistLocal(nextMode, nextRows);
  };

  const toggleUnit = (unit: PrimaryUnitItem, checked: boolean) => {
    const nextRows = syncRowsWithUnitToggle(unit, checked, rows, flattenPrimaryUnits(snapshot.curriculum_selection));
    setRows(nextRows); persistLocal(mode, nextRows);
  };

  const addRow = (baseTitle: string) => {
    const next = appendDraftRow(rows, mode, baseTitle);
    setRows(next); persistLocal(mode, next);
  };

  const removeRow = (index: number) => {
    const next = rows.filter((_, idx) => idx !== index);
    setRows(next); persistLocal(mode, next);
  };

  const updateRow = (index: number, patch: Partial<BatchRowDraft>) => {
    const next = patchDraftRow(rows, index, patch);
    setRows(next); persistLocal(mode, next);
  };

  const applyPrefill = () => {
    const suggestion = server?.prefill_suggestion;
    if (!suggestion || readOnly || busy) return;
    const nextRows = rowsFromPrefill(suggestion);
    setExpanded(true); setMode(suggestion.mode); setRows(nextRows);
    persistLocal(suggestion.mode, nextRows);
  };

  const save = async (commonValues: Record<string, unknown>) => {
    if (readOnly || busy) return false;
    const payload = {
      target_version: snapshot.version,
      expected_manifest_revision: server?.manifest?.manifest_revision ?? 0,
      mode, common_values: commonValues,
      rows: rows.map(r => ({
        row_id: r.row_id, group_id: r.group_id || null, group_mode: r.group_mode || null,
        title: r.title.trim(), variant_label: r.variant_label, scope_node_ids: r.scope_node_ids,
        ...(r.curriculum_selection ? { curriculum_selection: r.curriculum_selection } : {}),
        ...(r.reference_file ? { reference_file: r.reference_file } : {}),
        overrides: r.overrides,
      })),
    };
    const sig = `save-batch:${sid}:${JSON.stringify(payload)}`;
    if (pendingRef.current?.signature !== sig) pendingRef.current = { signature: sig, key: crypto.randomUUID() };
    setBusy(true); setError('');
    try {
      const resp = await api.saveBatchManifest(sid, payload, pendingRef.current.key);
      pendingRef.current = null;
      writeBatchBuffer(bufferKey, null);
      hydrateFromServer(resp);
      await onReload();
      if (resp.manifest && !resp.manifest.ready_for_generation) {
        const first = resp.manifest.rows.flatMap(r => r.validation_issues)[0];
        setError(first?.message || resp.manifest.stale_reason || '清单仍有待修正项目');
        return false;
      }
      return true;
    } catch (err) {
      setError(err instanceof Error ? err.message : '保存多卷清单失败，请重试');
      return false;
    } finally { setBusy(false); }
  };

  const collapseToSingle = async () => {
    if (readOnly || busy) return false;
    writeBatchBuffer(bufferKey, null);
    if (!server?.enabled || !server.manifest) {
      setExpanded(false); setRows([]); setDirtyFlag(false); setError('');
      return true;
    }
    const sig = `clear-batch:${sid}:${snapshot.version}:${server.manifest.manifest_revision}`;
    if (pendingRef.current?.signature !== sig) pendingRef.current = { signature: sig, key: crypto.randomUUID() };
    setBusy(true); setError('');
    try {
      const resp = await api.clearBatchManifest(sid, snapshot.version, server.manifest.manifest_revision, pendingRef.current.key);
      pendingRef.current = null;
      hydrateFromServer(resp);
      await onReload();
      return true;
    } catch (err) {
      setError(err instanceof Error ? err.message : '退回单卷失败，请重试');
      return false;
    } finally { setBusy(false); }
  };

  return {
    server, manifest: server?.manifest || null, prefill: server?.prefill_suggestion || null,
    prefillDismissed, dismissPrefill: () => setPrefillDismissed(true),
    enabled: expanded, mode, rows, dirty, busy, error,
    blocked: batchBlockingReasons(expanded, mode, rows),
    expand, switchMode, toggleUnit, addRow, removeRow, updateRow, applyPrefill, save, collapseToSingle,
  };
}

export type BatchManifestController = ReturnType<typeof useBatchManifest>;
