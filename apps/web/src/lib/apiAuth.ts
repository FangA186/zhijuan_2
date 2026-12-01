import {
  clearPreviewAccount,
  defaultCreditLogs,
  savePreviewAccount,
  type PreviewAccount,
} from './authSession';

const AUTH_API_BASE = (import.meta.env.VITE_API_BASE_URL || 'http://localhost:8000/v1').replace(/\/+$/, '');

interface ServerTeacherDto {
  user_id: string;
  name: string;
  phone?: string;
  email?: string;
  account_type?: 'teacher' | 'school';
  school_name?: string;
  stage?: 'primary' | 'junior' | 'senior';
  plan_id?: 'free' | 'pro' | 'school';
  plan_label?: string;
  credits?: number;
}

export interface RegisterPayload {
  name: string;
  identifier: string;
  password: string;
  accountType: 'teacher' | 'school';
  schoolName: string;
  stage: 'primary' | 'junior' | 'senior';
}

function toAccount(user: ServerTeacherDto): PreviewAccount {
  return savePreviewAccount({
    name: user.name || '教师',
    phone: user.phone || user.email || '',
    accountType: user.account_type === 'school' ? 'school' : 'teacher',
    schoolName: user.school_name || undefined,
    stage: user.stage === 'primary' || user.stage === 'senior' ? user.stage : 'junior',
    planId: user.plan_id === 'pro' || user.plan_id === 'school' ? user.plan_id : 'free',
    planLabel: user.plan_label || '体验版',
    credits: typeof user.credits === 'number' ? Math.max(0, Math.floor(user.credits)) : 30,
    creditLogs: defaultCreditLogs(),
  });
}

async function parseAuthResponse(res: Response): Promise<{ user: ServerTeacherDto }> {
  const data = await res.json().catch(() => ({})) as {
    user?: ServerTeacherDto;
    message?: string;
    detail?: string;
    error?: { message?: string };
  };
  if (!res.ok || !data.user) {
    const msg = data.message || data.error?.message || data.detail || '操作失败，请稍后重试。';
    throw new Error(msg);
  }
  return { user: data.user };
}

export async function registerTeacherAccount(payload: RegisterPayload): Promise<PreviewAccount> {
  const res = await fetch(`${AUTH_API_BASE}/auth/register`, {
    method: 'POST',
    credentials: 'include',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({
      name: payload.name.trim(),
      identifier: payload.identifier.trim(),
      password: payload.password,
      account_type: payload.accountType,
      school_name: payload.schoolName.trim(),
      stage: payload.stage,
    }),
  });
  const { user } = await parseAuthResponse(res);
  return toAccount(user);
}

export async function loginTeacherAccount(identifier: string, password: string): Promise<PreviewAccount> {
  const res = await fetch(`${AUTH_API_BASE}/auth/login`, {
    method: 'POST',
    credentials: 'include',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ identifier: identifier.trim(), password }),
  });
  const { user } = await parseAuthResponse(res);
  return toAccount(user);
}

export async function syncTeacherSession(): Promise<PreviewAccount | null> {
  try {
    const res = await fetch(`${AUTH_API_BASE}/auth/me`, {
      credentials: 'include',
      cache: 'no-store',
    });
    if (res.status === 401 || res.status === 403) {
      clearPreviewAccount();
      return null;
    }
    if (!res.ok) return null;
    const data = await res.json() as { user?: ServerTeacherDto };
    return data.user ? toAccount(data.user) : null;
  } catch {
    return null;
  }
}

export async function logoutTeacherAccount(): Promise<void> {
  try {
    await fetch(`${AUTH_API_BASE}/auth/logout`, {
      method: 'POST',
      credentials: 'include',
    });
  } catch {
    // Ignore network errors while clearing local session state.
  }
  clearPreviewAccount();
}
