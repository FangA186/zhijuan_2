import { ArrowUp, Layers, Loader2, RefreshCw } from 'lucide-react';
import type { FormEvent } from 'react';
import type {
  PresentationFieldErrors,
  PresentationFormValues,
} from '../../types/presentation';
import {
  PresentationAttachButton,
  PresentationMaterialChips,
  type PresentationMaterialsState,
} from './PresentationMaterials';
import type { CapabilityState } from './usePresentationCapabilities';

interface PresentationFormProps {
  materialsState: PresentationMaterialsState;
  form: PresentationFormValues;
  fieldErrors: PresentationFieldErrors;
  capabilityState: CapabilityState;
  capabilityError: string | null;
  submitting: boolean;
  isJobRunning: boolean;
  onFieldChange: (field: keyof PresentationFormValues, value: string) => void;
  onSubmit: () => void;
  onRecheckCapabilities: () => void;
}

export function PresentationForm({
  materialsState,
  form,
  fieldErrors,
  capabilityState,
  capabilityError,
  submitting,
  isJobRunning,
  onFieldChange,
  onSubmit,
  onRecheckCapabilities,
}: PresentationFormProps) {
  const interactionLocked = submitting || isJobRunning;
  const disabled = materialsState.blocked || interactionLocked || capabilityState === 'not_installed';
  const submitLabel = submitting ? '正在提交…' : isJobRunning ? '制作中…' : '生成 PPT';

  const handleSubmit = (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    if (!disabled) onSubmit();
  };

  return (
    <section className="ppt-composer-card" aria-label="创建演示文稿">
      {capabilityState === 'not_installed' && (
        <div className="ppt-alert ppt-alert-warning" role="status">
          <span>PPT 生成组件尚未就绪，当前暂不可发起生成。</span>
          <button type="button" className="ppt-ghost-btn" onClick={onRecheckCapabilities}>
            <RefreshCw size={14} aria-hidden="true" />重新检查
          </button>
        </div>
      )}
      {capabilityState === 'error' && (
        <div className="ppt-alert ppt-alert-error" role="alert">
          <span>{capabilityError || '无法连接 PPT 生成服务，请稍后重新检查。'}</span>
          <button type="button" className="ppt-ghost-btn" onClick={onRecheckCapabilities}>
            <RefreshCw size={14} aria-hidden="true" />重新检查
          </button>
        </div>
      )}

      <form onSubmit={handleSubmit} noValidate className="ppt-composer-form">
        <div className={`ppt-composer-box${fieldErrors.topic || fieldErrors.source_text || fieldErrors.slide_count ? ' has-error' : ''}`}>
          <div className="ppt-composer-topic">
            <label htmlFor="ppt-topic" className="sr-only">主题</label>
            <input
              id="ppt-topic"
              name="topic"
              type="text"
              value={form.topic}
              onChange={event => onFieldChange('topic', event.target.value)}
              placeholder="输入你的演示主题与用途，例如：给管理层做季度经营汇报…"
              aria-invalid={Boolean(fieldErrors.topic)}
              aria-describedby={fieldErrors.topic ? 'ppt-topic-error' : undefined}
            />
          </div>

          <div className="ppt-composer-divider" aria-hidden="true" />

          <div className="ppt-composer-source">
            <label htmlFor="ppt-source" className="sr-only">参考正文（选填）</label>
            <textarea
              id="ppt-source"
              name="source_text"
              rows={3}
              value={form.sourceText}
              onChange={event => onFieldChange('sourceText', event.target.value)}
              placeholder="补充参考正文（选填）：粘贴提纲、数据或讲稿，也可直接粘贴 PPT、Word、PDF、TXT 文件"
              aria-invalid={Boolean(fieldErrors.source_text)}
              aria-describedby={fieldErrors.source_text ? 'ppt-source-error' : undefined}
            />
          </div>

          <PresentationMaterialChips state={materialsState} disabled={interactionLocked} />

          <div className="ppt-composer-bar">
            <div className="ppt-composer-tools">
              <PresentationAttachButton state={materialsState} disabled={interactionLocked} />

              <label
                htmlFor="ppt-slides"
                className={`ppt-slides-pill${fieldErrors.slide_count ? ' is-invalid' : ''}`}
              >
                <Layers size={14} aria-hidden="true" />
                <span>页数</span>
                <input
                  id="ppt-slides"
                  name="slide_count"
                  type="text"
                  inputMode="numeric"
                  value={form.slideCount}
                  onChange={event => onFieldChange('slideCount', event.target.value)}
                  aria-label="页数（1 至 40）"
                  aria-invalid={Boolean(fieldErrors.slide_count)}
                  aria-describedby={fieldErrors.slide_count ? 'ppt-slides-error' : undefined}
                />
                <span className="ppt-slides-unit">页</span>
              </label>
            </div>

            <div className="ppt-composer-submit-group">
              <p className="ppt-cost-hint">生成将调用模型，可能产生费用。</p>
              <button type="submit" className="ppt-send-btn" disabled={disabled}>
                <span>{submitLabel}</span>
                {submitting
                  ? <Loader2 size={15} className="animate-spin" aria-hidden="true" />
                  : <ArrowUp size={15} strokeWidth={2.2} aria-hidden="true" />}
              </button>
            </div>
          </div>
        </div>

        {(fieldErrors.topic || fieldErrors.source_text || fieldErrors.slide_count) && (
          <div className="ppt-validation-row">
            {fieldErrors.topic && (
              <p id="ppt-topic-error" className="ppt-field-error" role="alert">{fieldErrors.topic}</p>
            )}
            {fieldErrors.source_text && (
              <p id="ppt-source-error" className="ppt-field-error" role="alert">{fieldErrors.source_text}</p>
            )}
            {fieldErrors.slide_count && (
              <p id="ppt-slides-error" className="ppt-field-error" role="alert">{fieldErrors.slide_count}</p>
            )}
          </div>
        )}
      </form>
    </section>
  );
}
