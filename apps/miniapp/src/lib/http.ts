import Taro from '@tarojs/taro';
import { readAuthToken } from './accountStore';
import { getApiBaseUrl } from './config';

export class ApiError extends Error {
  public readonly status: number;
  public readonly isNetwork: boolean;

  constructor(message: string, status: number, isNetwork = false) {
    super(message);
    this.name = 'ApiError';
    this.status = status;
    this.isNetwork = isNetwork;
  }
}

export interface RequestOpts {
  method?: 'GET' | 'POST' | 'PUT' | 'PATCH' | 'DELETE';
  data?: unknown;
  headers?: Record<string, string>;
  timeout?: number;
}

export async function requestJson<T>(path: string, opts: RequestOpts = {}): Promise<T> {
  const base = getApiBaseUrl();
  const cleanPath = path.startsWith('/') ? path : `/${path}`;
  const url = `${base}${cleanPath}`;
  const token = readAuthToken();
  const customHeaders = opts.headers || {};
  const hasAuth = Object.keys(customHeaders).some((k) => k.toLowerCase() === 'authorization');
  try {
    const res = await Taro.request({
      url,
      method: opts.method || 'GET',
      data: opts.data as string | Record<string, unknown> | undefined,
      timeout: opts.timeout || 15000,
      header: {
        'Content-Type': 'application/json',
        ...(token && !hasAuth ? { Authorization: `Bearer ${token}` } : {}),
        ...customHeaders,
      },
    });
    if (res.statusCode >= 200 && res.statusCode < 300) {
      return res.data as T;
    }
    const payload = res.data as Record<string, unknown> | undefined;
    const msg =
      (typeof payload?.message === 'string' && payload.message) ||
      (typeof payload?.detail === 'string' && payload.detail) ||
      `请求失败（${res.statusCode}）`;
    throw new ApiError(msg, res.statusCode, false);
  } catch (err) {
    if (err instanceof ApiError) throw err;
    throw new ApiError('无法连接本地服务，请确认后端已启动或检查地址配置。', 0, true);
  }
}
