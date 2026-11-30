export type PublicErrorCategory =
  | 'validation' | 'permission' | 'not_found' | 'conflict'
  | 'rate_limit' | 'upstream' | 'internal';

export type PublicError = {
  schema_version: 1;
  id: string;
  code: string;
  category: PublicErrorCategory;
  title: string;
  message: string;
  field_errors: Array<{ field: string; code: string; message: string }>;
  actions: Array<{ id: string; label: string; kind: 'retry' | 'navigate' | 'edit' | 'contact' | 'dismiss' }>;
  retryable: boolean;
  trace_id: string;
  explanation_source: 'ai' | 'fallback';
};

const fallback = (message: string, status = 0): PublicError => ({
  schema_version: 1,
  id: `offline-${Date.now()}-${Math.random().toString(36).slice(2, 8)}`,
  code: status ? `HTTP_${status}` : 'NETWORK_ERROR',
  category: status === 422 ? 'validation' : status === 401 || status === 403 ? 'permission'
    : status === 404 ? 'not_found' : status === 409 || status === 412 ? 'conflict'
    : status === 429 ? 'rate_limit' : status >= 500 ? 'upstream' : 'internal',
  title: '操作未能完成', message, field_errors: [], actions: [],
  retryable: status === 0 || status === 429 || status >= 500,
  trace_id: '', explanation_source: 'fallback',
});

/** Convert current and legacy API error formats into the public contract. */
export function normalizePublicError(value: unknown, status = 0): PublicError {
  const body = value && typeof value === 'object' ? value as Record<string, unknown> : {};
  const nested = body.error && typeof body.error === 'object'
    ? body.error as Record<string, unknown> : body;
  if (nested.schema_version === 1 && typeof nested.code === 'string') {
    return nested as unknown as PublicError;
  }
  const detail = nested.detail;
  const message = typeof detail === 'string' ? detail
    : typeof nested.message === 'string' ? nested.message
    : status ? `请求失败（${status}），请稍后重试。` : '网络连接失败，请检查网络后重试。';
  return fallback(message, status);
}

export async function normalizeResponseError(response: Response): Promise<PublicError> {
  let body: unknown;
  try { body = await response.clone().json(); } catch { body = undefined; }
  return normalizePublicError(body, response.status);
}

export function normalizePublicErrorEventData(data: string): PublicError {
  try { return normalizePublicError(JSON.parse(data)); }
  catch { return normalizePublicError({ message: data }); }
}
