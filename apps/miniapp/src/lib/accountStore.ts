import Taro from '@tarojs/taro';

export interface CreditLogEntry {
  id: string;
  title: string;
  detail: string;
  delta: number;
  createdAt: string;
}

export interface MiniAccount {
  userId?: string;
  name: string;
  phone: string;
  avatarUrl?: string;
  authProvider?: 'wechat' | 'phone' | 'demo';
  accountType: 'teacher' | 'school';
  schoolName?: string;
  stage: 'primary' | 'junior' | 'senior';
  planId: 'free' | 'pro' | 'school';
  planLabel: string;
  credits: number;
  syncedWeb?: boolean;
  creditLogs: CreditLogEntry[];
}

export interface WechatUserDto {
  user_id: string;
  name: string;
  avatar_url?: string;
  school_name?: string;
  stage: 'primary' | 'junior' | 'senior';
  plan_id: 'free' | 'pro' | 'school';
  plan_label: string;
  credits: number;
}

const KEY = 'zhijuan.miniapp.account.v1';
const TOKEN_KEY = 'zhijuan.miniapp.token.v1';

export function defaultCreditLogs(): CreditLogEntry[] {
  return [
    {
      id: 'seed-welcome',
      title: '新注册体验赠送',
      detail: '体验版礼遇 · 长期可用',
      delta: 30,
      createdAt: '2026-11-20 09:15',
    },
    {
      id: 'seed-sample-exam',
      title: '生成九年级数学期中卷',
      detail: '样例记录 · 消耗 6 点',
      delta: -6,
      createdAt: '2026-11-24 14:20',
    },
  ];
}

export function createDemoAccount(): MiniAccount {
  return {
    name: '林老师',
    phone: '13800138000',
    authProvider: 'demo',
    accountType: 'teacher',
    schoolName: '实验中学数学教研组',
    stage: 'junior',
    planId: 'free',
    planLabel: '体验版',
    credits: 230,
    syncedWeb: true,
    creditLogs: defaultCreditLogs(),
  };
}

export function accountFromWechatUser(user: WechatUserDto): MiniAccount {
  return {
    userId: user.user_id,
    name: user.name || '微信教师',
    phone: '',
    avatarUrl: user.avatar_url || '',
    authProvider: 'wechat',
    accountType: 'teacher',
    schoolName: user.school_name || undefined,
    stage: user.stage || 'junior',
    planId: user.plan_id || 'free',
    planLabel: user.plan_label || '体验版',
    credits: typeof user.credits === 'number' ? user.credits : 30,
    syncedWeb: false,
    creditLogs: defaultCreditLogs(),
  };
}

export function readAuthToken(): string {
  try {
    const raw = Taro.getStorageSync(TOKEN_KEY);
    return typeof raw === 'string' ? raw.trim() : '';
  } catch {
    return '';
  }
}

export function saveAuthToken(token: string): void {
  try {
    Taro.setStorageSync(TOKEN_KEY, token.trim());
  } catch {
    // ignore
  }
}

export function clearAuthToken(): void {
  try {
    Taro.removeStorageSync(TOKEN_KEY);
  } catch {
    // ignore
  }
}

export function readAccount(): MiniAccount | null {
  try {
    const raw = Taro.getStorageSync(KEY);
    if (!raw || typeof raw !== 'object' || typeof raw.name !== 'string') return null;
    return raw as MiniAccount;
  } catch {
    return null;
  }
}

export function saveAccount(account: MiniAccount): MiniAccount {
  try {
    Taro.setStorageSync(KEY, account);
  } catch {
    // ignore
  }
  return account;
}

export function clearAccount(): void {
  clearAuthToken();
  try {
    Taro.removeStorageSync(KEY);
  } catch {
    // ignore
  }
}

export function maskPhone(phone: string): string {
  const digits = phone.trim();
  if (/^1[3-9]\d{9}$/.test(digits)) {
    return `${digits.slice(0, 3)}****${digits.slice(7)}`;
  }
  return digits || '未绑定手机号';
}
