const ACTIVE_STATUSES = new Set(['QUEUED', 'RUNNING', 'RECONCILING']);

export const isTemplateSearchActive = (status?: string): boolean => ACTIVE_STATUSES.has(status || '');
export const blocksNewTemplateSearch = (status?: string): boolean => isTemplateSearchActive(status) || status === 'UNKNOWN';
export const isDefinitiveSearchRejection = (status?: number, code?: string, message?: string): boolean => {
  const notReady = code === 'SEARCH_NOT_READY' || [
    '检索提供商尚未配置', '独立模板检索 Hermes profile 尚未就绪',
    '当前只启用了经核验的 DeepSeek Anthropic 搜索提供商',
  ].includes(message || '');
  return notReady || (status !== undefined && status >= 400 && status < 500 && status !== 408);
};
