import { useCallback, useEffect, useRef, useState } from 'react';
import { createPresentationJob, PresentationApiError } from '../../lib/apiPresentations';
import type {
  ActivePresentationMeta,
  PendingPresentationSubmission,
  PresentationCreateRequest, PresentationMaterialRef,
  PresentationFieldErrors,
  PresentationFormValues,
  PresentationJob,
} from '../../types/presentation';
import {
  isPollingPresentationStatus,
  mapServerFieldErrors,
  samePresentationPayload,
  validatePresentationForm,
} from './presentationState';
import {
  initialFormFromSession,
  loadPresentationSession,
  savePresentationSession,
} from './presentationSessionStorage';
import { usePresentationDownload } from './usePresentationDownload';
import { usePresentationPolling } from './usePresentationPolling';

export interface PresentationNotice {
  status: number;
  message: string;
}

const getStorage = () => (typeof window !== 'undefined' ? window.sessionStorage : null);

export function usePresentationJob() {
  const initialSession = useRef(loadPresentationSession(getStorage()));
  const [form, setForm] = useState<PresentationFormValues>(
    () => initialFormFromSession(initialSession.current),
  );
  const [fieldErrors, setFieldErrors] = useState<PresentationFieldErrors>({});
  const [pendingSubmission, setPendingSubmission] = useState<PendingPresentationSubmission | null>(
    () => initialSession.current?.pendingSubmission ?? null,
  );
  const [activeMeta, setActiveMeta] = useState<ActivePresentationMeta | null>(
    () => initialSession.current?.activeJob ?? null,
  );
  const [job, setJob] = useState<PresentationJob | null>(null);
  const [submitting, setSubmitting] = useState(false);
  const [submitError, setSubmitError] = useState<PresentationNotice | null>(null);

  const submittingRef = useRef(false);
  const activeMetaRef = useRef(activeMeta);
  const pendingRef = useRef(pendingSubmission);
  const submitAbortRef = useRef<AbortController | null>(null);
  activeMetaRef.current = activeMeta;
  pendingRef.current = pendingSubmission;

  const persistSession = useCallback(
    (nextActive: ActivePresentationMeta | null, nextPending: PendingPresentationSubmission | null) => {
      if (!nextActive && !nextPending) {
        savePresentationSession(getStorage(), null);
        return;
      }
      savePresentationSession(getStorage(), {
        version: 1,
        ...(nextActive ? { activeJob: nextActive } : {}),
        ...(nextPending ? { pendingSubmission: nextPending } : {}),
      });
    },
    [],
  );

  const handleJobLoaded = useCallback((fetched: PresentationJob) => {
    setJob(fetched);
    const meta = activeMetaRef.current;
    if (meta && meta.jobId === fetched.job_id) {
      const updated = { ...meta, lastStatus: fetched.status };
      setActiveMeta(updated);
      persistSession(updated, pendingRef.current);
    }
  }, [persistSession]);

  const {
    checkingStatus, pollError, startPolling, stopPolling, clearPollError,
  } = usePresentationPolling({ onJobLoaded: handleJobLoaded });

  const {
    downloading, downloadError, clearDownloadError, downloadPptx: runDownload,
  } = usePresentationDownload(useCallback((jobId: string) => startPolling(jobId, true), [startPolling]));

  useEffect(() => {
    const restoredId = initialSession.current?.activeJob?.jobId;
    if (restoredId) startPolling(restoredId, true);
    return () => { submitAbortRef.current?.abort(); };
  }, [startPolling]);

  const dispatchCreate = useCallback(async (payload: PresentationCreateRequest, idempotencyKey: string) => {
    if (submittingRef.current) return;
    submittingRef.current = true;
    setSubmitting(true);
    setSubmitError(null);
    clearDownloadError();
    const pending: PendingPresentationSubmission = {
      idempotencyKey, payload, createdAt: new Date().toISOString(),
    };
    setPendingSubmission(pending);
    persistSession(activeMetaRef.current, pending);
    submitAbortRef.current?.abort();
    const controller = new AbortController();
    submitAbortRef.current = controller;
    try {
      const created = await createPresentationJob(payload, idempotencyKey, { signal: controller.signal });
      if (controller.signal.aborted) return;
      const nextMeta: ActivePresentationMeta = {
        jobId: created.job_id, topic: payload.topic, slideCount: payload.slide_count, lastStatus: created.status,
      };
      setPendingSubmission(null);
      setActiveMeta(nextMeta);
      setJob(created);
      clearPollError();
      setFieldErrors({});
      persistSession(nextMeta, null);
      if (isPollingPresentationStatus(created.status)) startPolling(created.job_id, false);
      else stopPolling();
    } catch (err) {
      if (controller.signal.aborted) return;
      const apiErr = err instanceof PresentationApiError ? err : null;
      const status = apiErr?.status ?? 0;
      const message = apiErr?.message || '提交失败，请检查连接后重试。';
      if (status === 422 || status === 403 || status === 409) {
        if (status === 422) setFieldErrors(mapServerFieldErrors(apiErr?.publicError));
        setPendingSubmission(null);
        persistSession(activeMetaRef.current, null);
      }
      setSubmitError({ status, message });
    } finally {
      submittingRef.current = false;
      setSubmitting(false);
    }
  }, [clearDownloadError, clearPollError, persistSession, startPolling, stopPolling]);

  const submitForm = useCallback((references: PresentationMaterialRef[] = []) => {
    if (submittingRef.current) return;
    const result = validatePresentationForm(form, references);
    if (!result.valid) {
      setFieldErrors(result.fieldErrors);
      setSubmitError(null);
      return;
    }
    setFieldErrors({});
    const current = pendingRef.current;
    const key = current && samePresentationPayload(current.payload, result.payload)
      ? current.idempotencyKey
      : globalThis.crypto.randomUUID();
    void dispatchCreate(result.payload, key);
  }, [dispatchCreate, form]);

  const recoverPending = useCallback(() => {
    const current = pendingRef.current;
    if (!current || submittingRef.current) return;
    void dispatchCreate(current.payload, current.idempotencyKey);
  }, [dispatchCreate]);

  const discardPending = useCallback(() => {
    setPendingSubmission(null);
    setSubmitError(null);
    persistSession(activeMetaRef.current, null);
  }, [persistSession]);

  const refreshJob = useCallback(() => {
    const id = job?.job_id || activeMetaRef.current?.jobId;
    if (!id) return;
    clearDownloadError();
    startPolling(id, true);
  }, [clearDownloadError, job?.job_id, startPolling]);

  const clearActiveJob = useCallback(() => {
    stopPolling();
    setActiveMeta(null);
    setJob(null);
    clearPollError();
    clearDownloadError();
    persistSession(null, pendingRef.current);
  }, [clearDownloadError, clearPollError, persistSession, stopPolling]);

  const updateField = useCallback((field: keyof PresentationFormValues, value: string) => {
    setForm(prev => ({ ...prev, [field]: value }));
    const key = field === 'sourceText' ? 'source_text' : field === 'slideCount' ? 'slide_count' : 'topic';
    setFieldErrors(prev => (prev[key] ? { ...prev, [key]: undefined } : prev));
  }, []);

  return {
    form, fieldErrors, pendingSubmission, activeMeta, job,
    submitting, checkingStatus, downloading,
    isJobRunning: isPollingPresentationStatus(job?.status),
    submitError, pollError, downloadError,
    updateField, submitForm, recoverPending, discardPending,
    refreshJob, clearActiveJob,
    downloadPptx: useCallback(() => void runDownload(job), [job, runDownload]),
  };
}
