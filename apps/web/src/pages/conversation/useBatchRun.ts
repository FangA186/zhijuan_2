import { useCallback, useEffect, useRef, useState } from 'react';
import { api } from '../../lib/api';
import type { BatchManifest } from '../../types/batchManifest';
import type { BatchRun } from '../../types/batchRun';
import type { WorkbenchSnapshot } from '../../types/conversation';

const ACTIVE_RUN_STATES = new Set(['QUEUED', 'BLUEPRINTING', 'RUNNING', 'RECONCILING']);

export function useBatchRun(
  snapshot: WorkbenchSnapshot,
  enabled: boolean,
  readOnly: boolean,
  onReload: () => Promise<void>,
) {
  const sid = snapshot.session_id;
  const [runs, setRuns] = useState<BatchRun[]>([]);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');
  const pendingRef = useRef<{ sig: string; key: string } | null>(null);
  const seqRef = useRef(0);

  const refresh = useCallback(async () => {
    if (!enabled || !sid) { setRuns([]); return; }
    const token = ++seqRef.current;
    try {
      const resp = await api.listSessionBatchRuns(sid);
      if (token === seqRef.current) setRuns(resp.items || []);
    } catch { /* Non-blocking initial load */ }
  }, [sid, enabled]);

  useEffect(() => { setError(''); void refresh(); }, [sid, enabled, refresh]);

  const latest = runs[0] || null;
  const isActive = Boolean(latest && ACTIVE_RUN_STATES.has(latest.status));

  useEffect(() => {
    if (!isActive || !latest) return;
    const timer = window.setInterval(() => {
      void api.getBatchRun(latest.run_id).then(updated => {
        setRuns(prev => prev.map(r => r.run_id === updated.run_id ? updated : r));
      }).catch(() => {});
    }, 3000);
    return () => window.clearInterval(timer);
  }, [isActive, latest?.run_id]);

  const start = async (manifest: BatchManifest, budgetTokens: number, reopen = false) => {
    if (readOnly || busy) return false;
    const body = {
      target_version: snapshot.version,
      expected_manifest_revision: manifest.manifest_revision,
      budget_tokens_limit: budgetTokens,
      authorize_model: true,
      reopen,
    };
    const sig = `start-run:${sid}:${manifest.manifest_revision}:${budgetTokens}:${reopen}`;
    if (pendingRef.current?.sig !== sig) pendingRef.current = { sig, key: crypto.randomUUID() };
    setBusy(true); setError('');
    try {
      const created = await api.startBatchRun(sid, body, pendingRef.current.key);
      pendingRef.current = null;
      setRuns(prev => [created, ...prev.filter(r => r.run_id !== created.run_id)]);
      await onReload();
      return true;
    } catch (err) {
      setError(err instanceof Error ? err.message : '发起多卷生成失败，请重试');
      return false;
    } finally { setBusy(false); }
  };

  const cancelRemaining = async () => {
    if (!latest || readOnly || busy) return false;
    const sig = `cancel-run:${latest.run_id}`;
    if (pendingRef.current?.sig !== sig) pendingRef.current = { sig, key: crypto.randomUUID() };
    setBusy(true); setError('');
    try {
      const updated = await api.cancelBatchRun(latest.run_id, pendingRef.current.key);
      pendingRef.current = null;
      setRuns(prev => prev.map(r => r.run_id === updated.run_id ? updated : r));
      return true;
    } catch (err) {
      setError(err instanceof Error ? err.message : '取消剩余任务失败');
      return false;
    } finally { setBusy(false); }
  };

  const retryItem = async (itemId: string, extraBudget = 0) => {
    if (!latest || readOnly || busy) return false;
    const sig = `retry-item:${latest.run_id}:${itemId}:${extraBudget}`;
    if (pendingRef.current?.sig !== sig) pendingRef.current = { sig, key: crypto.randomUUID() };
    setBusy(true); setError('');
    try {
      const updated = await api.retryBatchItem(latest.run_id, itemId, true, extraBudget, pendingRef.current.key);
      pendingRef.current = null;
      setRuns(prev => prev.map(r => r.run_id === updated.run_id ? updated : r));
      return true;
    } catch (err) {
      setError(err instanceof Error ? err.message : '重试此卷失败');
      return false;
    } finally { setBusy(false); }
  };

  return { runs, latest, isActive, busy, error, start, cancelRemaining, retryItem, refresh };
}

export type BatchRunController = ReturnType<typeof useBatchRun>;
