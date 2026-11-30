import { api } from '../../lib/api';
import type { WorkbenchSnapshot } from '../../types/conversation';

export async function controlRequest(snapshot: Pick<WorkbenchSnapshot, 'session_id' | 'version'>,
  path: string, body?: unknown): Promise<WorkbenchSnapshot> {
  const digest = await crypto.subtle.digest('SHA-256', new TextEncoder().encode(JSON.stringify([snapshot.session_id, snapshot.version, path, body])));
  const key = 'control-' + Array.from(new Uint8Array(digest), x => x.toString(16).padStart(2, '0')).join('');
  const response = await fetch(api.workbenchUrl(`sessions/${encodeURIComponent(snapshot.session_id)}/${path}`), {
    method: 'POST', headers: { 'Content-Type': 'application/json', 'If-Match': String(snapshot.version), 'Idempotency-Key': key },
    body: body === undefined ? undefined : JSON.stringify(body), signal: AbortSignal.timeout(20000),
  });
  const result = await response.json();
  if (!response.ok) throw new Error(typeof result.detail === 'string' ? result.detail
    : typeof result.detail?.message === 'string' ? result.detail.message : '操作未通过，请核对输入或重新读取状态。');
  return result;
}

export async function readMaterial(session: string, id: string): Promise<{ text: string; truncated: boolean }> {
  const response = await fetch(api.workbenchUrl(`sessions/${encodeURIComponent(session)}/materials/${encodeURIComponent(id)}`),
    { signal: AbortSignal.timeout(15000) });
  const value = await response.json();
  if (!response.ok) throw new Error(typeof value.detail === 'string' ? value.detail : '材料尚不可读取，请手动输入修订文字。');
  return value;
}
