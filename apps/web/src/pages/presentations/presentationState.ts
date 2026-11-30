import type {
  PresentationCreateRequest,
  PresentationFieldErrors,
  PresentationFormValues,
  PresentationMaterialRef,
  PresentationStatus,
} from '../../types/presentation';
import type { PublicError } from '../../lib/publicError';

export const TOPIC_MAX_LENGTH = 500;
export const SOURCE_TEXT_MAX_LENGTH = 50000;
export const SLIDE_COUNT_MIN = 1;
export const SLIDE_COUNT_MAX = 40;
export const DEFAULT_SLIDE_COUNT = '8';

export type ValidationResult =
  | { valid: true; payload: PresentationCreateRequest }
  | { valid: false; fieldErrors: PresentationFieldErrors };

export function validatePresentationForm(values: PresentationFormValues, materials: PresentationMaterialRef[] = []): ValidationResult {
  const fieldErrors: PresentationFieldErrors = {};
  const topic = values.topic.trim();
  const sourceText = values.sourceText.trim();
  const rawSlides = values.slideCount.trim();

  if (!topic) {
    fieldErrors.topic = '请输入演示主题';
  } else if (topic.length > TOPIC_MAX_LENGTH) {
    fieldErrors.topic = `主题不能超过 ${TOPIC_MAX_LENGTH} 字`;
  }

  if (sourceText.length > SOURCE_TEXT_MAX_LENGTH) {
    fieldErrors.source_text = `参考正文不能超过 ${SOURCE_TEXT_MAX_LENGTH} 字`;
  }

  let slideCount = 0;
  if (!/^\d+$/.test(rawSlides)) {
    fieldErrors.slide_count = `页数须为 ${SLIDE_COUNT_MIN} 至 ${SLIDE_COUNT_MAX} 的整数`;
  } else {
    slideCount = Number(rawSlides);
    if (!Number.isSafeInteger(slideCount) || slideCount < SLIDE_COUNT_MIN || slideCount > SLIDE_COUNT_MAX) {
      fieldErrors.slide_count = `页数须为 ${SLIDE_COUNT_MIN} 至 ${SLIDE_COUNT_MAX} 的整数`;
    }
  }

  if (Object.keys(fieldErrors).length > 0) {
    return { valid: false, fieldErrors };
  }
  return {
    valid: true,
    payload: { ...(materials.length ? { materials } : {}), topic, source_text: sourceText, slide_count: slideCount, authorize_model: true },
  };
}

export function samePresentationPayload(
  a: PresentationCreateRequest,
  b: PresentationCreateRequest,
): boolean {
  return (
    a.topic === b.topic &&
    a.source_text === b.source_text &&
    a.slide_count === b.slide_count &&
    (a.materials ?? []).length === (b.materials ?? []).length &&
    (a.materials ?? []).every((item, i) => item.id === b.materials?.[i]?.id && item.role === b.materials[i].role) &&
    a.authorize_model === b.authorize_model
  );
}

export function isPollingPresentationStatus(status?: PresentationStatus | null): boolean {
  return status === 'QUEUED' || status === 'RUNNING';
}

export interface PresentationStatusDisplay {
  label: string;
  detail: string;
  tone: 'working' | 'success' | 'error' | 'warning';
}

export function presentationStatusDisplay(status: PresentationStatus): PresentationStatusDisplay {
  switch (status) {
    case 'QUEUED':
      return { label: '排队中', detail: '任务已提交，正在等待开始制作。', tone: 'working' };
    case 'RUNNING':
      return { label: '正在制作', detail: '正在生成可编辑演示文稿，请稍候。', tone: 'working' };
    case 'COMPLETED':
      return { label: '已生成', detail: '演示文稿已就绪，可下载为可编辑 PowerPoint。', tone: 'success' };
    case 'FAILED':
      return { label: '生成失败', detail: '本次制作未能完成，调整内容后可重新生成。', tone: 'error' };
    case 'RECONCILING':
      return {
        label: '生成结果待核对',
        detail: '模型调用结果暂未确认，可能已产生费用。请重新查询原任务，勿重复提交。',
        tone: 'warning',
      };
  }
}

const ERROR_CODE_TEXT: Record<string, string> = {
  PRESENTATION_MATERIAL_CHANGED: '附件已变化，请重新上传。',
  PRESENTATION_TEMPLATE_MISMATCH: '生成文件未通过模板核对，请检查版式模板。',
  DSH_TERMINAL_UNKNOWN: '模型调用结果暂未确认，请重新查询原任务，勿重复提交。',
  DSH_PROVIDER_NOT_CONFIGURED: '模型服务尚未配置。',
  DSH_PROVIDER_AUTH_FAILED: '模型服务认证失败。',
  DSH_OUTPUT_TRUNCATED: '生成内容被截断，请适当精简参考正文或页数后重试。',
  DSH_TURN_FAILED: '模型执行未能完成，请稍后重试。',
  PPTX_SLIDE_COUNT_MISMATCH: '生成的页数与设定不符，请重新生成。',
  INVALID_PPTX_PACKAGE: '生成的演示文件结构未通过校验，请重新生成。',
  INVALID_EDITABLE_PPTX: '生成的演示文件未通过可编辑校验，请重新生成。',
  INVALID_PPT_MASTER_RECEIPT: '导出回执校验未通过，请重新生成。',
  PPT_MASTER_NOT_INSTALLED: 'PPT 生成组件尚未安装。',
  PPT_MASTER_VERSION_CHANGED: 'PPT 生成组件版本已变更，请重新发起生成。',
  PRESENTATION_GENERATION_FAILED: '演示文稿生成失败，请调整输入后重试。',
};

export function presentationErrorDetail(errorCode?: string): string {
  if (!errorCode) return '演示文稿生成失败，请调整输入后重试。';
  return ERROR_CODE_TEXT[errorCode] || '演示文稿生成失败，请调整输入后重试。';
}

export function mapServerFieldErrors(publicError?: PublicError | null): PresentationFieldErrors {
  const mapped: PresentationFieldErrors = {};
  if (!publicError?.field_errors?.length) return mapped;
  for (const item of publicError.field_errors) {
    if (item.field === 'topic') mapped.topic = item.message;
    else if (item.field === 'source_text') mapped.source_text = item.message;
    else if (item.field === 'slide_count') mapped.slide_count = item.message;
  }
  return mapped;
}
