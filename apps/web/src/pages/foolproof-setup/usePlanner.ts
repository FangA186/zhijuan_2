import { useEffect, useRef, useState } from 'react';
import { api } from '../../lib/api';
import type { PlanningJob } from '../../types/planning';
import type { ExamSpec } from '../../types/spec';
import type { LoadedFoolproofSetupState } from './useFoolproofSetupBase';

export function usePlanner(state: LoadedFoolproofSetupState) {
  const [planning, setPlanning] = useState<PlanningJob | null>(null);
  const [planningError, setPlanningError] = useState('');
  const latest = useRef(state); latest.current = state;
  const fingerprint = useRef(JSON.stringify(state.spec));
  const pendingKey = useRef<string | null>(null);
  const [connecting, setConnecting] = useState(true);
  const alive = useRef(true);
  const [pollCycle, setPollCycle] = useState(0);
  const pollGeneration = useRef(0);
  const receive = (job: PlanningJob | null) => {
    if (!alive.current) return;
    setPlanning(job);
    if (!job?.stale && job?.status === 'COMPLETED' && job.result && fingerprint.current === JSON.stringify(latest.current.spec)) {
      latest.current.setPreview(job.result);
      latest.current.setPreviewSpec(fingerprint.current);
    }
  };
  useEffect(() => {
    alive.current = true;
    const generation = ++pollGeneration.current;
    let timer: ReturnType<typeof setTimeout>;
    let stopped = false;
    let failures = 0;
    const current = () => !stopped && generation === pollGeneration.current;
    const read = async () => {
      if (!current()) return;
      if (typeof document !== 'undefined' && document.hidden) {
        timer = setTimeout(read, 15000); return;
      }
      try {
        const job = await api.getPlanning();
        if (!current()) return;
        receive(job); failures = 0; setPlanningError(''); setConnecting(false);
        if (job && ['QUEUED', 'RUNNING', 'RECONCILING'].includes(job.status)) {
          timer = setTimeout(read, job.status === 'RECONCILING' ? 5000 : 1500);
        }
      } catch {
        if (!current()) return;
        failures += 1;
        setPlanningError('读取规划记录失败；只查询已有任务状态，不会重新调用模型。连续失败后暂停查询，请刷新页面重新读取。');
        setConnecting(true);
        if (failures < 5) timer = setTimeout(read, Math.min(1500 * 2 ** failures, 30000));
      }
    };
    void read();
    return () => { stopped = true; alive.current = false; clearTimeout(timer); };
  }, [pollCycle]);
  const beginPlanning = async (saved: ExamSpec) => {
    pollGeneration.current += 1;
    fingerprint.current = JSON.stringify(saved);
    pendingKey.current ??= crypto.randomUUID();
    setConnecting(true);
    try {
      const job = await api.startPlanning(pendingKey.current);
      receive(job); pendingKey.current = null; setPlanningError('');
    } catch (error) {
      setPlanningError(`${error instanceof Error ? error.message : '规划启动结果未知'}；请读取任务状态后再操作。`);
      // Preserve this key across manual retries after a lost response.
      throw error;
    } finally { setConnecting(false); setPollCycle(value => value + 1); }
  };
  const cancelPlanning = async () => {
    if (planning) {
      try {
        pollGeneration.current += 1;
        receive(await api.cancelPlanning(planning.job_id));
      }
      catch (error) { setPlanningError(error instanceof Error ? error.message : '取消失败'); }
      finally { setPollCycle(value => value + 1); }
    }
  };
  const planningBusy = connecting || planning?.status === 'QUEUED' || planning?.status === 'RUNNING' || planning?.status === 'RECONCILING';
  return { planning, planningError, planningBusy, beginPlanning, cancelPlanning };
}
