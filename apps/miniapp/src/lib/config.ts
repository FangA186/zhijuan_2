import Taro from '@tarojs/taro';

const API_BASE_KEY = 'zhijuan.miniapp.api_base.v1';
export const DEFAULT_API_BASE = 'http://127.0.0.1:8000/v1';

export function getApiBaseUrl(): string {
  try {
    const saved = Taro.getStorageSync(API_BASE_KEY);
    if (typeof saved === 'string' && saved.trim()) {
      return saved.trim().replace(/\/+$/, '');
    }
  } catch {
    // ignore storage errors
  }
  return DEFAULT_API_BASE;
}

export function setApiBaseUrl(url: string): string {
  const clean = (url.trim() || DEFAULT_API_BASE).replace(/\/+$/, '');
  try {
    Taro.setStorageSync(API_BASE_KEY, clean);
  } catch {
    // ignore
  }
  return clean;
}

export function uid(prefix = 'zj'): string {
  return `${prefix}-${Date.now().toString(36)}-${Math.random().toString(36).slice(2, 8)}`;
}
