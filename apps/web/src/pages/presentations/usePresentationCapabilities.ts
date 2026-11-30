import { useCallback, useEffect, useRef, useState } from 'react';
import {
  getPresentationCapabilities,
  PresentationApiError,
} from '../../lib/apiPresentations';
import type { PresentationCapabilities } from '../../types/presentation';

export type CapabilityState = 'loading' | 'ready' | 'not_installed' | 'error';

export function usePresentationCapabilities() {
  const [state, setState] = useState<CapabilityState>('loading');
  const [capabilities, setCapabilities] = useState<PresentationCapabilities | null>(null);
  const [errorMessage, setErrorMessage] = useState<string | null>(null);
  const abortRef = useRef<AbortController | null>(null);

  const check = useCallback(async () => {
    abortRef.current?.abort();
    const controller = new AbortController();
    abortRef.current = controller;
    setState('loading');
    setErrorMessage(null);
    try {
      const data = await getPresentationCapabilities({ signal: controller.signal });
      if (controller.signal.aborted) return;
      setCapabilities(data);
      setState(data.installed ? 'ready' : 'not_installed');
    } catch (err) {
      if (controller.signal.aborted) return;
      const msg = err instanceof PresentationApiError
        ? err.message
        : '无法检查 PPT 生成服务状态，请稍后重新检查。';
      setCapabilities(null);
      setErrorMessage(msg);
      setState('error');
    }
  }, []);

  useEffect(() => {
    void check();
    return () => {
      abortRef.current?.abort();
    };
  }, [check]);

  return {
    capabilityState: state,
    capabilities,
    capabilityError: errorMessage,
    recheckCapabilities: check,
  };
}
