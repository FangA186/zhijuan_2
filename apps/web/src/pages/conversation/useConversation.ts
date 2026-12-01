import { controlRequest } from './controlRequest';
import { active } from './conversationActivity';
import { subscribeSessionPopstate, syncSessionUrl } from './sessionUrlHistory';
import { useCallback, useEffect, useRef, useState } from 'react';
import { api } from '../../lib/api';
import { requirementsActions } from './requirementsActions';
import { useComposerResume, useWorkbenchRole } from './useComposerResume';
import { sendConversationDraft } from './conversationSend';
import type { ConversationFileReferences, WorkbenchSessionSummary, WorkbenchSnapshot } from '../../types/conversation';
import { canRepairStructure } from './StructureRepairAction';
import { canRetrySemantics } from './SemanticRetryAction';
import { semanticRetryOperation, semanticRetryPending } from './semanticRetryRequest';
import { canRetryFailedGeneration } from './FailedGenerationRetryAction';
import { failedGenerationRetryOperation, failedGenerationRetryPending } from './failedGenerationRetryRequest';
import { canRetryCompletion } from './CompletionRetryAction';
import { completionRetryOperation, completionRetryPending } from './completionRetryRequest';

export function useConversation() {
  const [snapshot, setSnapshot] = useState<WorkbenchSnapshot | null>(null);
  const [sessions, setSessions] = useState<WorkbenchSessionSummary[]>([]);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');
  const hasReference = Boolean(snapshot?.files?.some(file => file.kind === 'original' && file.source_purpose === 'template' && file.status === 'READY'));
  const {text,setText,files,setFiles,purposes} = useComposerResume(snapshot?.session_id,hasReference,setError);
  const [preparingSend, setPreparingSend] = useState(false);
  const preparing = useRef(false);
  const [role, setRole] = useWorkbenchRole();
  const [lastRead, setLastRead] = useState({ task: '', time: '' });
  const [subscription, setSubscription] = useState(0);
  const [repairRequested, setRepairRequested] = useState('');
  const attempt = useRef(0);
  const inFlight = useRef(false);
  const pending = useRef<{ kind: string; signature: string; key: string;
    operation: (key: string) => Promise<WorkbenchSnapshot> } | null>(null);
  const currentId = useRef(new URLSearchParams(window.location.search).get('session') || '');
  const apply = useCallback((next: WorkbenchSnapshot) => {
    if (!next.session_id || !Number.isInteger(next.version) || !Array.isArray(next.messages) || !Array.isArray(next.files)) {
      throw new Error('工作台返回状态不完整，请重新读取');
    }
    currentId.current = next.session_id;
    setSnapshot(previous => previous?.session_id === next.session_id && previous.version > next.version ? previous : next);
    syncSessionUrl(next.session_id);
  }, []);
  const list = useCallback(async () => {
    const result = await api.getWorkbenchSessions();
    setSessions(result.items);
  }, []);
  const load = useCallback(async (id?: string, previousError = '') => {
    const token = ++attempt.current;
    setBusy(true); setError(previousError);
    try {
      let next = await api.getWorkbenchSession(id || currentId.current || 'current');
      if (!id && role === 'teacher' && next.controls?.pending) next = await controlRequest(next, 'interrupt/reconcile');
      if (!id && token === attempt.current) setLastRead({ task: next.task?.id || '', time: new Date().toLocaleTimeString('zh-CN') });
      if (token === attempt.current) { apply(next); setSubscription(value => value + 1); await list(); }
    } catch (err) {
      if (token === attempt.current) setError(err instanceof Error ? err.message : '工作台读取失败');
    } finally { if (token === attempt.current) setBusy(false); }
  }, [apply, list, role]);
  useEffect(() => {
    const id = new URLSearchParams(window.location.search).get('session');
    if (id) void load(id);
    else void list().catch((err: { status?: number }) => setError(err?.status === 403 || err?.status === 401 ? '请先登录教师账号。' : '历史试卷列表读取失败，请重新读取。'));
    const off = subscribeSessionPopstate(() => { attempt.current += 1; currentId.current = ''; setBusy(false); setError(''); setSnapshot(null); }, s => void load(s));
    return () => { attempt.current += 1; off(); };
  }, [load,list]);
  useEffect(() => {
    if (!snapshot || !active(snapshot)) return;
    const id = snapshot.session_id;
    const events = new EventSource(api.workbenchUrl(`sessions/${encodeURIComponent(id)}/events`));
    let reading = false, disposed = false;
    const refresh = async () => {
      if (reading || disposed) return;
      reading = true;
      try {
        const next = await api.getWorkbenchSession(id);
        if (!disposed && currentId.current === id) { apply(next); setError(''); }
        if (!active(next)) { events.close(); window.clearInterval?.(timer); }
      } catch (err) { if (!disposed && currentId.current === id) setError(err instanceof Error ? err.message : '进度读取失败'); }
      finally { reading = false; }
    };
    const timer = window.setInterval?.(() => { void refresh(); }, 5000);
    events.onmessage = () => { void refresh(); };
    events.addEventListener('snapshot', refresh);
    events.onopen = () => { void refresh(); };
    events.onerror = () => {
      events.close();
      if (!disposed && currentId.current === id) setError('进度连接中断，正在定时读取状态；不会重复提交任务。');
    };
    return () => { disposed = true; window.clearInterval?.(timer); events.close(); };
  }, [snapshot?.session_id, snapshot?.task?.id, snapshot?.task?.status, snapshot?.workflow?.stage,
    snapshot?.reference_layout?.status, snapshot?.reference_layout?.job_status,
    snapshot?.reference_layout?.adaptation?.status, snapshot?.guidance?.requirements_hint?.status, subscription, apply]);
  const mutate = async (kind: string, signature: string, operation: (key: string) => Promise<WorkbenchSnapshot>) => {
    if (busy || inFlight.current) return false;
    inFlight.current = true;
    const token = ++attempt.current;
    if (pending.current?.kind !== kind || pending.current.signature !== signature) {
      pending.current = { kind, signature, key: crypto.randomUUID(), operation };
    }
    setBusy(true); setError('');
    try {
      const next = await pending.current.operation(pending.current.key);
      if (token !== attempt.current) return false;
      apply(next); pending.current = null;
      await list().catch(() => { setError('操作结果已读取，历史列表刷新失败，请重新读取。'); });
      return true;
    } catch (err) {
      const status = (err as { status?: number })?.status;
      if (status === 409 || status === 412 || (['semantic-rebind-retry', 'retry-failed-generation', 'retry-completion'].includes(kind) && status === 422)) {
        pending.current = null;
        if (currentId.current) void load(currentId.current, err instanceof Error ? err.message : '提交失败，请核对会话状态。');
      }
      if (token === attempt.current) setError(err instanceof Error ? err.message : '请求失败，请重新读取状态后核对结果。');
      return false;
    } finally { inFlight.current = false; if (token === attempt.current) setBusy(false); }
  };
  const send = async (value = text, refs: ConversationFileReferences = {}) => {
    if (!snapshot || busy || inFlight.current || preparing.current) return;
    preparing.current = true;
    setPreparingSend(true);
    const draft = { snapshot, text: value, files: [...files], role, uploadPurpose: { structure_upload_indexes: [...purposes.uploadPurpose.structure_upload_indexes] }, refs: {
      referenced_file_ids: [...(refs.referenced_file_ids || [])],
      referenced_upload_indexes: [...(refs.referenced_upload_indexes || [])],
    } };
    try {
      if (await sendConversationDraft({ ...draft, mutate, error: setError })) {
        setFiles([]);
        setText('');
        return true;
      }
      return false;
    } finally {
      preparing.current = false;
      setPreparingSend(false);
    }
  };
  const upload = send;
  const resumeGeneration = async () => {
    if (!snapshot?.workflow?.generation_job_id) return;
    let resumed = false;
    if (await mutate('resume', snapshot.workflow.generation_job_id, async () => {
      if (!resumed) { await api.resumeGenerationJob(snapshot.exam_id); resumed = true; }
      return api.getWorkbenchSession(snapshot.session_id);
    })) setSubscription(value => value + 1);
  };
  const repairStructure = async () => {
    const repair = snapshot?.structure_repair;
    if (!snapshot || !repair || !canRepairStructure(snapshot, busy, repairRequested) || inFlight.current) return;
    setRepairRequested(repair.parent_job_id);
    await mutate('structure-repair', `${snapshot.session_id}:${repair.parent_job_id}`,
      key => api.repairWorkbenchStructure(snapshot.session_id, snapshot.version, key));
  };
  const rebindSemantics = async () => {
    if (role !== 'teacher' || !snapshot?.native_layout || busy || inFlight.current ||
        ['QUEUED', 'RUNNING', 'RECONCILING'].includes(snapshot.task?.status || '')) return;
    await mutate('semantic-rebind', `${snapshot.session_id}:${snapshot.version}`,
      key => api.rebindWorkbenchSemantics(snapshot.session_id, snapshot.version, key));
  };
  const retrySemantics = async () => {
    if (!canRetrySemantics(snapshot, busy, semanticRetryPending(snapshot)) || !snapshot || inFlight.current) return;
    await mutate('semantic-rebind-retry', `${snapshot.session_id}:${snapshot.semantic_retry!.previous_job_id}`,
      semanticRetryOperation(api, snapshot));
  };
  const retryFailedGeneration = async () => {
    if (!canRetryFailedGeneration(snapshot, busy, failedGenerationRetryPending(snapshot)) || !snapshot || inFlight.current) return;
    await mutate('retry-failed-generation', `${snapshot.session_id}:${snapshot.generation_retry!.generation_job_id}:${snapshot.generation_retry!.job_version}`,
      failedGenerationRetryOperation(api, snapshot));
  };
  const retryCompletion = async () => {
    if (!snapshot || !canRetryCompletion(snapshot, busy, completionRetryPending(snapshot)) || inFlight.current) return;
    await mutate('retry-completion', `${snapshot.session_id}:${snapshot.completion_retry!.job_id}`,
      completionRetryOperation(api, snapshot));
  };
  const retryUpload = async () => {
    if (!snapshot || busy || inFlight.current) return;
    return mutate('retry-upload', `${snapshot.session_id}:${snapshot.version}`,
      key => api.retryWorkbenchUpload(snapshot.session_id, key));
  };
  const create = () => role === 'teacher' && mutate('create', 'new', key => api.createWorkbenchSession(key));
  const undo = () => snapshot?.undo?.available && mutate('undo', snapshot.undo.command_id,
    key => api.undoWorkbenchCommand(snapshot.session_id, snapshot.undo!.command_id, snapshot.version, key));
  const select = (id: string) => {
    if (text || files.length) { setError('请先发送或清空当前输入和附件，再切换试卷。'); return; }
    const target = new URL(window.location.href);
    target.searchParams.set('session',id);
    window.location.assign(target);
  };
  const submitGuidance = (values: Record<string, unknown>, confirm = true, ackSource = false) => {
    if (!snapshot) return;
    return mutate('guidance', JSON.stringify([snapshot.session_id, snapshot.version, values, confirm, ackSource]),
      key => api.submitWorkbenchGuidance(snapshot.session_id, snapshot.version, values, key, confirm, ackSource));
  };
  return { lastRead, returnToMaterials: () => snapshot && role === 'teacher' && mutate('return-to-materials', String(snapshot.version), () => controlRequest(snapshot, 'interrupt/return-to-materials')), ...requirementsActions(snapshot, role, mutate), ...purposes, snapshot, sessions, busy: busy || preparingSend, sending: preparingSend, error, text, setText, files, setFiles, role, setRole,
    reloadHistory: () => list().then(()=>setError('')).catch(()=>setError('历史试卷列表读取失败，请重新读取。')), load, send, upload, create, undo, select, submitGuidance, resumeGeneration, repairStructure, repairRequested, rebindSemantics, retryUpload,
    retrySemantics, semanticRetryPending: semanticRetryPending(snapshot),
    retryFailedGeneration, failedGenerationRetryPending: failedGenerationRetryPending(snapshot),
    retryCompletion, completionRetryPending: completionRetryPending(snapshot) };
}
