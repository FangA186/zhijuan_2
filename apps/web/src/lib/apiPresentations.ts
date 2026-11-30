import { normalizePublicError, normalizeResponseError } from './publicError';
import type { PublicError } from './publicError';
import type {
  DownloadedPresentation,
  PresentationCapabilities,
  PresentationCreateRequest,
  PresentationMaterial,
  PresentationJob,
} from '../types/presentation';

export type {
  DownloadedPresentation,
  PresentationArtifact,
  PresentationCapabilities,
  PresentationCreateRequest,
  PresentationJob,
  PresentationStatus,
} from '../types/presentation';

export interface PresentationRequestOptions {
  signal?: AbortSignal;
  baseUrl?: string;
  timeoutMs?: number;
  fetchImpl?: typeof fetch;
}

export class PresentationApiError extends Error {
  public readonly status: number;
  public readonly code: string;
  public readonly publicError: PublicError;
  public readonly isNetworkError: boolean;

  constructor(publicError: PublicError, status: number, isNetworkError = false) {
    super(publicError.message);
    this.name = 'PresentationApiError';
    this.status = status;
    this.code = publicError.code;
    this.publicError = publicError;
    this.isNetworkError = isNetworkError;
  }
}

const DEFAULT_API_BASE_URL = 'http://localhost:8000/v1';

export function presentationApiBaseUrl(): string {
  const env = (import.meta as { env?: Record<string, string | undefined> }).env;
  return (env?.VITE_API_BASE_URL || DEFAULT_API_BASE_URL).replace(/\/+$/, '');
}

export function resolvePresentationDownloadUrl(
  job: Pick<PresentationJob, 'job_id' | 'download_url'>,
  apiBaseUrl = presentationApiBaseUrl(),
): string {
  const cleanBase = apiBaseUrl.replace(/\/+$/, '');
  const path = job.download_url || `${cleanBase}/presentations/jobs/${encodeURIComponent(job.job_id)}/file`;
  if (/^https?:\/\//i.test(path)) return path;
  const originBase = /^https?:\/\//i.test(cleanBase)
    ? cleanBase
    : typeof window !== 'undefined'
      ? new URL(cleanBase, window.location.origin).toString()
      : `http://localhost:8000${cleanBase.startsWith('/') ? cleanBase : `/${cleanBase}`}`;
  return new URL(path, originBase).toString();
}

export function extractPresentationFilename(contentDisposition: string | null, jobId: string): string {
  if (contentDisposition) {
    const utf8Match = contentDisposition.match(/filename\*=UTF-8''([^;\s]+)/i);
    if (utf8Match?.[1]) {
      try { return decodeURIComponent(utf8Match[1]); } catch { /* fallback below */ }
    }
    const quoted = contentDisposition.match(/filename="([^"]+)"/i) || contentDisposition.match(/filename=([^;\s]+)/i);
    if (quoted?.[1]) return quoted[1].trim();
  }
  return `presentation-${jobId}.pptx`;
}

function createRequestSignal(callerSignal?: AbortSignal, timeoutMs = 15000) {
  const controller = new AbortController();
  let timedOut = false;
  const onCallerAbort = () => controller.abort(callerSignal?.reason);
  if (callerSignal) {
    if (callerSignal.aborted) controller.abort(callerSignal.reason);
    else callerSignal.addEventListener('abort', onCallerAbort, { once: true });
  }
  const timer = timeoutMs > 0 ? setTimeout(() => {
    timedOut = true;
    controller.abort(new Error('REQUEST_TIMEOUT'));
  }, timeoutMs) : null;
  return {
    signal: controller.signal,
    wasTimeout: () => timedOut,
    cleanup: () => {
      if (timer !== null) clearTimeout(timer);
      if (callerSignal) callerSignal.removeEventListener('abort', onCallerAbort);
    },
  };
}

async function performFetch(
  url: string,
  init: RequestInit,
  options: PresentationRequestOptions = {},
  defaultTimeoutMs = 15000,
): Promise<Response> {
  const fetchFn = options.fetchImpl || fetch;
  const req = createRequestSignal(options.signal, options.timeoutMs ?? defaultTimeoutMs);
  try {
    return await fetchFn(url, { ...init, signal: req.signal });
  } catch (err) {
    if (options.signal?.aborted) throw err;
    const message = req.wasTimeout()
      ? '请求超时，请检查服务连接后重试。'
      : '网络连接失败，请检查服务是否可用后重试。';
    throw new PresentationApiError(normalizePublicError({ message }, 0), 0, true);
  } finally {
    req.cleanup();
  }
}

async function parseJsonOrThrow<T>(response: Response): Promise<T> {
  if (!response.ok) {
    throw new PresentationApiError(await normalizeResponseError(response), response.status, false);
  }
  return response.json() as Promise<T>;
}

export async function getPresentationCapabilities(
  options: PresentationRequestOptions = {},
): Promise<PresentationCapabilities> {
  const baseUrl = (options.baseUrl || presentationApiBaseUrl()).replace(/\/+$/, '');
  const res = await performFetch(`${baseUrl}/presentations/capabilities`, { method: 'GET' }, options, 8000);
  return parseJsonOrThrow<PresentationCapabilities>(res);
}

export async function createPresentationJob(
  payload: PresentationCreateRequest,
  idempotencyKey: string,
  options: PresentationRequestOptions = {},
): Promise<PresentationJob> {
  const baseUrl = (options.baseUrl || presentationApiBaseUrl()).replace(/\/+$/, '');
  const res = await performFetch(`${baseUrl}/presentations/jobs`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json', 'Idempotency-Key': idempotencyKey },
    body: JSON.stringify(payload),
  }, options, 20000);
  return parseJsonOrThrow<PresentationJob>(res);
}

export async function getPresentationJob(
  jobId: string,
  options: PresentationRequestOptions = {},
): Promise<PresentationJob> {
  const baseUrl = (options.baseUrl || presentationApiBaseUrl()).replace(/\/+$/, '');
  const res = await performFetch(
    `${baseUrl}/presentations/jobs/${encodeURIComponent(jobId)}`,
    { method: 'GET' },
    options,
    10000,
  );
  return parseJsonOrThrow<PresentationJob>(res);
}

export async function downloadPresentationFile(
  job: Pick<PresentationJob, 'job_id' | 'download_url'>,
  options: PresentationRequestOptions = {},
): Promise<DownloadedPresentation> {
  const url = resolvePresentationDownloadUrl(job, options.baseUrl || presentationApiBaseUrl());
  const res = await performFetch(url, { method: 'GET' }, options, 30000);
  if (!res.ok) {
    throw new PresentationApiError(await normalizeResponseError(res), res.status, false);
  }
  const blob = await res.blob();
  if (blob.size === 0) {
    const publicError = normalizePublicError({ message: '下载到的演示文件为空，请重新查询任务。' }, 409);
    throw new PresentationApiError(publicError, 409, false);
  }
  return {
    blob,
    filename: extractPresentationFilename(res.headers.get('Content-Disposition'), job.job_id),
    contentType: res.headers.get('Content-Type') || blob.type || '',
  };
}

export async function uploadPresentationMaterial(file: File, options: PresentationRequestOptions = {}) {
  const base = options.baseUrl || presentationApiBaseUrl();
  const res = await performFetch(`${base}/presentations/materials?filename=${encodeURIComponent(file.name)}`, {
    method: 'POST', headers: { 'Content-Type': 'application/octet-stream' }, body: file,
  }, options, 200000);
  return parseJsonOrThrow<PresentationMaterial>(res);
}
