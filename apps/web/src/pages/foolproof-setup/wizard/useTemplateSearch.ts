import { useEffect, useRef, useState } from 'react';
import { api } from '../../../lib/api';
import type { TemplateSearchJob, TemplateSearchPayload } from '../../../types/regionalTemplate';
import { blocksNewTemplateSearch, isDefinitiveSearchRejection, isTemplateSearchActive } from './templateSearchStatus';

const JOB_KEY = 'zhijuan_template_search_job_id';
const PENDING_KEY = 'zhijuan_template_search_pending';
function readPending(): { key: string; payload: TemplateSearchPayload } | null {
  try { return JSON.parse(localStorage.getItem(PENDING_KEY) || 'null'); } catch { return null; }
}

export function useTemplateSearch() {
  const [jobId, setJobId] = useState(() => localStorage.getItem(JOB_KEY) || '');
  const [job, setJob] = useState<TemplateSearchJob | null>(null);
  const [pending, setPending] = useState(readPending);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');
  const [pollError, setPollError] = useState('');
  const [pollRevision, setPollRevision] = useState(0);
  const epoch = useRef(0);
  const jobRef = useRef(job); jobRef.current = job;

  useEffect(() => {
    if (!jobId) return;
    const token = ++epoch.current;
    let alive = true;
    let timer: ReturnType<typeof setTimeout>;
    const poll = async () => {
      try {
        const next = await api.getTemplateSearchJob(jobId);
        if (!alive || token !== epoch.current || jobId !== localStorage.getItem(JOB_KEY)) return;
        setJob(next); setPollError('');
        if (isTemplateSearchActive(next.status)) timer = setTimeout(poll, 1500);
      } catch (err) {
        if (!alive || token !== epoch.current) return;
        setPollError(err instanceof Error ? err.message : '读取搜索任务失败；状态尚未确认');
        if (isTemplateSearchActive(jobRef.current?.status)) timer = setTimeout(poll, 3000);
      }
    };
    void poll();
    return () => { alive = false; clearTimeout(timer); };
  }, [jobId, pollRevision]);

  const accept = async (request: { key: string; payload: TemplateSearchPayload }, preservePendingOnReject = false) => {
    if (busy) return;
    setBusy(true); setError('');
    try {
      const accepted = await api.startTemplateSearch(request.payload, request.key);
      localStorage.setItem(JOB_KEY, accepted.job_id);
      localStorage.removeItem(PENDING_KEY);
      setPending(null); setJob(accepted); setJobId(accepted.job_id); setPollRevision(value => value + 1);
    } catch (err) {
      const status = typeof err === 'object' && err !== null && 'status' in err ? Number(err.status) : undefined;
      const code = typeof err === 'object' && err !== null && 'code' in err ? String(err.code) : undefined;
      if (isDefinitiveSearchRejection(status, code, err instanceof Error ? err.message : undefined)) {
        if (preservePendingOnReject) {
          localStorage.setItem(PENDING_KEY, JSON.stringify(request)); setPending(request);
          setError(`接口拒绝了同一待对账请求（HTTP ${status}）；原幂等请求键已保留，可在状态恢复后用同一请求对账。${err instanceof Error ? err.message : ''}`);
        } else {
          localStorage.removeItem(PENDING_KEY); setPending(null);
          setError(`搜索请求被接口拒绝（HTTP ${status}）：${err instanceof Error ? err.message : '请修正检索条件后再试'}。`);
        }
      } else {
        setPending(request);
        setError(`启动结果未知：${err instanceof Error ? err.message : '网络响应中断'}。可用同一幂等请求键对账，不会自动重发。`);
      }
    } finally { setBusy(false); }
  };

  const reconcile = async () => { if (pending) await accept(pending, true); };

  const search = async (payload: TemplateSearchPayload) => {
    if (busy || jobId && !job || blocksNewTemplateSearch(job?.status)) return;
    const next = { key: crypto.randomUUID(), payload };
    localStorage.setItem(PENDING_KEY, JSON.stringify(next));
    localStorage.removeItem(JOB_KEY); ++epoch.current;
    setPending(next); setJob(null); setJobId(''); setError(''); setPollError('');
    await accept(next);
  };

  const refresh = async () => {
    if (!jobId || busy) return;
    const token = ++epoch.current;
    setBusy(true); setPollError('');
    try {
      const next = await api.getTemplateSearchJob(jobId);
      if (token !== epoch.current || jobId !== localStorage.getItem(JOB_KEY)) return;
      setJob(next);
      if (isTemplateSearchActive(next.status)) setPollRevision(value => value + 1);
    } catch (err) {
      if (token !== epoch.current) return;
      setPollError(err instanceof Error ? err.message : '读取搜索任务失败；状态尚未确认');
    } finally { setBusy(false); }
  };

  const cancel = async () => {
    if (!jobId || busy) return;
    ++epoch.current; setBusy(true); setPollError('');
    try {
      const cancelled = await api.cancelTemplateSearch(jobId); setJob(cancelled);
      if (isTemplateSearchActive(cancelled.status)) setPollRevision(value => value + 1);
    } catch (err) {
      setJob(current => current ? { ...current, status: 'RECONCILING', error: err instanceof Error ? err.message : '取消状态未知' } : current);
      setPollRevision(value => value + 1);
    } finally { setBusy(false); }
  };

  return { job, jobId, pending, busy, error, pollError, search, reconcile, refresh, cancel,
    isActive: isTemplateSearchActive(job?.status), blocksNewSearch: blocksNewTemplateSearch(job?.status),
    isRestoring: Boolean(jobId && !job) };
}
