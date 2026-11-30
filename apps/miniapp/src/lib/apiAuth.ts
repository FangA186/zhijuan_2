import Taro from '@tarojs/taro';
import { readAuthToken, type WechatUserDto } from './accountStore';
import { getApiBaseUrl } from './config';
import { ApiError, requestJson } from './http';

export interface WechatLoginResponse {
  access_token: string;
  token_type: 'Bearer';
  expires_at: string;
  is_new_user: boolean;
  user: WechatUserDto;
}

export interface WechatProfilePatch {
  name?: string;
  school_name?: string;
  stage?: 'primary' | 'junior' | 'senior';
  avatar_url?: string;
}

export function resolveAvatarSrc(avatarUrl?: string): string {
  const raw = (avatarUrl || '').trim();
  if (!raw) return '';
  if (/^(https?:|wxfile:|data:)/i.test(raw)) return raw;
  const base = getApiBaseUrl();
  const origin = base.replace(/\/v1\/?$/, '');
  return raw.startsWith('/') ? `${origin}${raw}` : `${base}/${raw}`;
}

export function loginWithWechatCode(
  code: string,
  profile?: { nickname?: string; avatar_url?: string },
): Promise<WechatLoginResponse> {
  return requestJson<WechatLoginResponse>('/auth/wechat/login', {
    method: 'POST',
    data: { code, ...(profile || {}) },
  });
}

export function fetchWechatMe(): Promise<{ user: WechatUserDto }> {
  return requestJson<{ user: WechatUserDto }>('/auth/wechat/me');
}

export function updateWechatMe(patch: WechatProfilePatch): Promise<{ user: WechatUserDto }> {
  return requestJson<{ user: WechatUserDto }>('/auth/wechat/me', {
    method: 'PATCH',
    data: patch,
  });
}

export async function uploadWechatAvatar(
  filePath: string,
): Promise<{ avatar_url: string; user: WechatUserDto }> {
  const token = readAuthToken();
  const url = `${getApiBaseUrl()}/auth/wechat/avatar`;
  const res = await Taro.uploadFile({
    url,
    filePath,
    name: 'file',
    header: token ? { Authorization: `Bearer ${token}` } : {},
  });
  let payload: Record<string, unknown> = {};
  try {
    payload = JSON.parse(res.data || '{}') as Record<string, unknown>;
  } catch {
    payload = {};
  }
  if (res.statusCode >= 200 && res.statusCode < 300 && payload.user) {
    return payload as unknown as { avatar_url: string; user: WechatUserDto };
  }
  const msg =
    (typeof payload.message === 'string' && payload.message) || `头像上传失败（${res.statusCode}）`;
  throw new ApiError(msg, res.statusCode, false);
}

export function logoutWechatSession(): Promise<{ ok: boolean }> {
  return requestJson<{ ok: boolean }>('/auth/wechat/logout', { method: 'POST' });
}
