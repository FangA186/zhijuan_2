import { useCallback, useEffect, useRef, useState } from 'react';
import {
  downloadPresentationFile,
  PresentationApiError,
} from '../../lib/apiPresentations';
import type { PresentationJob } from '../../types/presentation';

function triggerBrowserDownload(blob: Blob, filename: string): void {
  const objectUrl = URL.createObjectURL(blob);
  const link = document.createElement('a');
  link.href = objectUrl;
  link.download = filename;
  document.body.appendChild(link);
  link.click();
  link.remove();
  window.setTimeout(() => URL.revokeObjectURL(objectUrl), 1000);
}

export function usePresentationDownload(onConflictReload: (jobId: string) => void) {
  const [downloading, setDownloading] = useState(false);
  const [downloadError, setDownloadError] = useState<string | null>(null);
  const abortRef = useRef<AbortController | null>(null);
  const onConflictRef = useRef(onConflictReload);
  onConflictRef.current = onConflictReload;

  useEffect(() => () => abortRef.current?.abort(), []);

  const clearDownloadError = useCallback(() => setDownloadError(null), []);

  const downloadPptx = useCallback(async (job: PresentationJob | null) => {
    if (!job || job.status !== 'COMPLETED' || downloading) return;
    setDownloading(true);
    setDownloadError(null);
    abortRef.current?.abort();
    const controller = new AbortController();
    abortRef.current = controller;
    try {
      const file = await downloadPresentationFile(job, { signal: controller.signal });
      if (controller.signal.aborted) return;
      triggerBrowserDownload(file.blob, file.filename);
    } catch (err) {
      if (controller.signal.aborted) return;
      const apiErr = err instanceof PresentationApiError ? err : null;
      setDownloadError(apiErr?.message || '下载演示文件失败，请稍后重试。');
      if (apiErr?.status === 409) onConflictRef.current(job.job_id);
    } finally {
      setDownloading(false);
    }
  }, [downloading]);

  return {
    downloading,
    downloadError,
    clearDownloadError,
    downloadPptx,
  };
}
