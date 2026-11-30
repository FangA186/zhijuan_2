import { useCallback, useEffect, useRef, useState } from 'react';
import { getPresentationJob, PresentationApiError } from '../../lib/apiPresentations';
import type { PresentationJob } from '../../types/presentation';
import { isPollingPresentationStatus } from './presentationState';

const POLL_INTERVAL_MS = 2500;
const MAX_TRANSIENT_RETRIES = 2;

export interface PollNotice {
  status: number;
  message: string;
}

interface UsePresentationPollingOptions {
  onJobLoaded: (job: PresentationJob) => void;
}

export function usePresentationPolling({ onJobLoaded }: UsePresentationPollingOptions) {
  const [checkingStatus, setCheckingStatus] = useState(false);
  const [pollError, setPollError] = useState<PollNotice | null>(null);
  const abortRef = useRef<AbortController | null>(null);
  const timerRef = useRef<number | null>(null);
  const tokenRef = useRef(0);
  const onJobLoadedRef = useRef(onJobLoaded);
  onJobLoadedRef.current = onJobLoaded;

  const stopPolling = useCallback(() => {
    tokenRef.current += 1;
    abortRef.current?.abort();
    abortRef.current = null;
    if (timerRef.current !== null) {
      window.clearTimeout(timerRef.current);
      timerRef.current = null;
    }
    setCheckingStatus(false);
  }, []);

  const pollOnce = useCallback(async (jobId: string, retryCount: number, token: number) => {
    abortRef.current?.abort();
    const controller = new AbortController();
    abortRef.current = controller;
    setCheckingStatus(true);
    try {
      const fetched = await getPresentationJob(jobId, { signal: controller.signal });
      if (token !== tokenRef.current || controller.signal.aborted) return;
      setPollError(null);
      setCheckingStatus(false);
      onJobLoadedRef.current(fetched);
      if (isPollingPresentationStatus(fetched.status)) {
        timerRef.current = window.setTimeout(
          () => void pollOnce(jobId, 0, token),
          POLL_INTERVAL_MS,
        );
      }
    } catch (err) {
      if (token !== tokenRef.current || controller.signal.aborted) return;
      setCheckingStatus(false);
      const status = err instanceof PresentationApiError ? err.status : 0;
      const message = err instanceof PresentationApiError
        ? err.message
        : '无法获取任务状态，请重新查询。';
      setPollError({ status, message });
      if ((status === 0 || status >= 500) && retryCount < MAX_TRANSIENT_RETRIES) {
        timerRef.current = window.setTimeout(
          () => void pollOnce(jobId, retryCount + 1, token),
          (retryCount + 1) * 3500,
        );
      }
    }
  }, []);

  const startPolling = useCallback((jobId: string, immediate: boolean) => {
    stopPolling();
    const token = tokenRef.current;
    if (immediate) {
      void pollOnce(jobId, 0, token);
    } else {
      timerRef.current = window.setTimeout(() => void pollOnce(jobId, 0, token), POLL_INTERVAL_MS);
    }
  }, [pollOnce, stopPolling]);

  const clearPollError = useCallback(() => setPollError(null), []);

  useEffect(() => () => stopPolling(), [stopPolling]);

  return {
    checkingStatus,
    pollError,
    startPolling,
    stopPolling,
    clearPollError,
  };
}
