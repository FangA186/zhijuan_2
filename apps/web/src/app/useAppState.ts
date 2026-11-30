import { useEffect, useRef, useState } from 'react';
import { api } from '../lib/api';
import { GeneratedCandidate } from '../types/candidate';
import { ExamSpec } from '../types/spec';
import { TERMINAL_STATUSES } from '../pages/job-progress/jobProgressHelpers';
import { GenerationRuntimeState } from '../types/job';
import { AppView, UserRole } from '../types/workbench';

export function useAppState() {
  const getInitialView = (): AppView => {
    const params = new URLSearchParams(window.location.search);
    const v = params.get('view') as AppView;
    if (['setup', 'paper', 'history', 'review', 'debug', 'project'].includes(v)) return v;
    if (window.location.pathname.startsWith('/project')) return 'project';
    return 'setup';
  };

  const [appView, setAppViewRaw] = useState<AppView>(getInitialView);
  const [isGenerating, setIsGenerating] = useState(false);
  const [currentRole, setCurrentRole] = useState<UserRole>('teacher');
  const [draft, setDraft] = useState<ExamSpec | null>(null);
  const [candidates, setCandidates] = useState<GeneratedCandidate[]>([]);
  const [draftError, setDraftError] = useState('');
  const [generationState, setGenerationState] = useState<GenerationRuntimeState | null>(null);
  const [generationChecking, setGenerationChecking] = useState(true);
  const [etagConflict, setEtagConflict] = useState<string | null>(null);
  const [draftReloadNonce, setDraftReloadNonce] = useState(0);
  const disposedRef = useRef(false);

  const setAppView = (view: AppView) => {
    setAppViewRaw(view);
    const url = new URL(window.location.href);
    url.searchParams.set('view', view);
    window.history.pushState({ view }, '', url.toString());
  };

  useEffect(() => {
    const onPopState = () => {
      const params = new URLSearchParams(window.location.search);
      const v = (params.get('view') as AppView) || 'setup';
      setAppViewRaw(v);
    };
    window.addEventListener('popstate', onPopState);
    return () => window.removeEventListener('popstate', onPopState);
  }, []);

  const reportDraftFailure = (err: unknown) => {
    const e = err as { status?: number; errorType?: string; message?: string };
    if (e?.errorType === 'ETAG_CONFLICT' || e?.status === 412) {
      setEtagConflict('当前草稿版本已在别处更新（版本号冲突）。为避免静默丢弃你的编辑，请选择：');
      return;
    }
    setDraftError(`读取草稿失败：${e?.message || String(err)}`);
  };

  const loadDraftSpec = async (force = false) => {
    try {
      const spec = await api.getExamSpec();
      if (!disposedRef.current) {
        setDraft((current) => (force || !current ? spec : current));
        setDraftError('');
      }
    } catch (err: unknown) {
      console.error(err);
      if (!disposedRef.current) reportDraftFailure(err);
    }
  };

  const syncDraft = async () => {
    try {
      const spec = await api.getExamSpec();
      if (disposedRef.current) return;
      setDraft((current) => current ?? spec);
      setDraftError('');
    } catch (err: unknown) {
      console.error(err);
      if (!disposedRef.current) reportDraftFailure(err);
      return;
    }
    try {
      const fresh = await api.getCandidates();
      if (!disposedRef.current) setCandidates(fresh);
    } catch (err) {
      console.error('读取候选失败', err);
    }
  };

  const checkResumeJob = async () => {
    try {
      const job = await api.getCurrentJob('current');
      if (disposedRef.current || !job) return;
      if (!TERMINAL_STATUSES.includes(job.status)) {
        setIsGenerating(true);
        setAppView('paper');
      }
    } catch {}
  };

  const refreshGeneration = async () => {
    setGenerationChecking(true);
    const state = await api.fetchGenerationReadiness();
    if (disposedRef.current) return;
    setGenerationState(state);
    setGenerationChecking(false);
  };
  const handleRecheckGeneration = () => { void refreshGeneration(); };

  useEffect(() => {
    disposedRef.current = false;
    void syncDraft();
    void checkResumeJob();
    void refreshGeneration();
    const timer = window.setInterval(() => { void refreshGeneration(); }, 15000);
    return () => {
      disposedRef.current = true;
      window.clearInterval(timer);
    };
  }, []);

  const handleReloadDraft = () => {
    setEtagConflict(null);
    setDraftReloadNonce((nonce) => nonce + 1);
    void loadDraftSpec(true);
  };

  const handleStartGeneration = (spec: ExamSpec) => {
    setDraft(spec);
    setIsGenerating(true);
    setAppView('paper');
  };

  const handleNewExam = () => {
    setAppView('setup');
    void loadDraftSpec(true);
  };

  const handleResetData = () => {
    api.resetMockData();
    window.location.reload();
  };

  const handleCandidatesUpdated = (fresh: GeneratedCandidate[]) => {
    setCandidates(fresh);
    setIsGenerating(false);
  };

  const gradeSubject = [draft?.grade_label, draft?.subject_label].filter(Boolean).join('');
  const titleInfo = draft
    ? `${gradeSubject ? gradeSubject + ' · ' : ''}满分${((draft.total_score_x100 || 10000) / 100).toFixed(0)}分 (${draft.duration_minutes || 90}分钟)`
    : undefined;

  return {
    appView, setAppView, isGenerating, currentRole, setCurrentRole, draft, candidates,
    setCandidates, draftError, generationState, generationChecking,
    draftReloadNonce, etagConflict, setEtagConflict, handleReloadDraft,
    handleStartGeneration, handleNewExam, handleResetData,
    handleCandidatesUpdated, handleRecheckGeneration, titleInfo,
  };
}
