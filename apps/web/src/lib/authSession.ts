export interface CreditLogEntry {
  id: string;
  title: string;
  detail: string;
  delta: number;
  createdAt: string;
}

export interface PreviewAccount {
  name: string;
  phone: string;
  accountType: 'teacher' | 'school';
  schoolName?: string;
  stage: 'primary' | 'junior' | 'senior';
  planId: 'free' | 'pro' | 'school';
  planLabel: string;
  credits: number;
  creditLogs?: CreditLogEntry[];
}

const STORAGE_KEY = 'zhijuan.preview_account.v1';

export function defaultCreditLogs(): CreditLogEntry[] {
  return [
    {
      id: 'seed-welcome',
      title: '新注册体验赠送',
      detail: '体验版注册礼遇 · 长期可用',
      delta: 30,
      createdAt: '2026-11-20 09:15',
    },
  ];
}

export function createDemoPreviewAccount(): PreviewAccount {
  return {
    name: '林老师',
    phone: '13800138000',
    accountType: 'teacher',
    schoolName: '实验中学数学教研组',
    stage: 'junior',
    planId: 'free',
    planLabel: '体验版',
    credits: 30,
    creditLogs: defaultCreditLogs(),
  };
}

export function readPreviewAccount(): PreviewAccount | null {
  try {
    const raw = window.localStorage.getItem(STORAGE_KEY);
    if (!raw) return null;
    const parsed = JSON.parse(raw) as Partial<PreviewAccount>;
    if (!parsed || typeof parsed.name !== 'string' || typeof parsed.credits !== 'number') {
      return null;
    }
    const logs = Array.isArray(parsed.creditLogs)
      ? parsed.creditLogs.filter(
        (item): item is CreditLogEntry => Boolean(item && typeof item.id === 'string' && typeof item.title === 'string' && typeof item.delta === 'number'),
      )
      : defaultCreditLogs();
    return {
      name: parsed.name,
      phone: typeof parsed.phone === 'string' ? parsed.phone : '',
      accountType: parsed.accountType === 'school' ? 'school' : 'teacher',
      schoolName: typeof parsed.schoolName === 'string' ? parsed.schoolName : undefined,
      stage: parsed.stage === 'primary' || parsed.stage === 'senior' ? parsed.stage : 'junior',
      planId: parsed.planId === 'pro' || parsed.planId === 'school' ? parsed.planId : 'free',
      planLabel: typeof parsed.planLabel === 'string' ? parsed.planLabel : '体验版',
      credits: Math.max(0, Math.floor(parsed.credits)),
      creditLogs: logs,
    };
  } catch {
    return null;
  }
}

export function savePreviewAccount(account: PreviewAccount): PreviewAccount {
  try {
    window.localStorage.setItem(STORAGE_KEY, JSON.stringify(account));
  } catch {
    // Ignore storage quota or private-mode errors.
  }
  return account;
}

export function clearPreviewAccount(): void {
  try {
    window.localStorage.removeItem(STORAGE_KEY);
  } catch {
    // Ignore storage errors.
  }
}

export function maskPhone(phone: string): string {
  const digits = phone.trim();
  if (/^1[3-9]\d{9}$/.test(digits)) {
    return `${digits.slice(0, 3)}****${digits.slice(7)}`;
  }
  return digits || '未绑定手机号';
}

export function isValidMainlandPhone(value: string): boolean {
  return /^1[3-9]\d{9}$/.test(value.trim());
}

export function isValidAccountIdentifier(value: string): boolean {
  const trimmed = value.trim();
  return isValidMainlandPhone(trimmed) || /^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(trimmed);
}
