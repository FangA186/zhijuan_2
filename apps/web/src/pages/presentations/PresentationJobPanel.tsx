import { Download, Loader2, RefreshCw } from 'lucide-react';
import { formatFileSize } from '../../lib/fileSize';
import type {
  ActivePresentationMeta,
  PendingPresentationSubmission,
  PresentationJob,
} from '../../types/presentation';
import {
  isPollingPresentationStatus,
  presentationErrorDetail,
  presentationStatusDisplay,
} from './presentationState';
import type { PresentationNotice } from './usePresentationJob';

interface PresentationJobPanelProps {
  pendingSubmission: PendingPresentationSubmission | null;
  activeMeta: ActivePresentationMeta | null;
  job: PresentationJob | null;
  submitting: boolean;
  checkingStatus: boolean;
  downloading: boolean;
  submitError: PresentationNotice | null;
  pollError: PresentationNotice | null;
  downloadError: string | null;
  onRecoverPending: () => void;
  onDiscardPending: () => void;
  onRefreshJob: () => void;
  onClearActiveJob: () => void;
  onDownloadPptx: () => void;
}

export function PresentationJobPanel({
  pendingSubmission,
  activeMeta,
  job,
  submitting,
  checkingStatus,
  downloading,
  submitError,
  pollError,
  downloadError,
  onRecoverPending,
  onDiscardPending,
  onRefreshJob,
  onClearActiveJob,
  onDownloadPptx,
}: PresentationJobPanelProps) {
  const jobId = job?.job_id || activeMeta?.jobId || '';
  const display = job ? presentationStatusDisplay(job.status) : null;
  const showPendingCard = Boolean(pendingSubmission && !submitting);
  const showSubmitError = Boolean(submitError && !showPendingCard);
  const showJobCard = Boolean(jobId);

  if (!showPendingCard && !showSubmitError && !showJobCard) return null;

  return (
    <div className="ppt-status-stack">
      {showPendingCard && pendingSubmission && (
        <section className="ppt-card ppt-card-warning" role="alert">
          <div className="ppt-job-header">
            <div>
              <span className="ppt-badge ppt-badge-warning">上次提交尚未确认</span>
              <p className="ppt-job-topic">
                {pendingSubmission.payload.topic}（{pendingSubmission.payload.slide_count} 页）
              </p>
            </div>
            <div className="ppt-job-actions">
              <button
                type="button"
                className="ppt-action-btn"
                disabled={submitting}
                onClick={onRecoverPending}
              >
                恢复上次提交
              </button>
              <button
                type="button"
                className="ppt-secondary-btn"
                disabled={submitting}
                onClick={onDiscardPending}
              >
                放弃
              </button>
            </div>
          </div>
          <p className="ppt-job-detail">
            {submitError?.message || '提交响应未确认，恢复时将沿用原请求键，避免重复创建。'}
          </p>
        </section>
      )}

      {showSubmitError && submitError && (
        <div className="ppt-alert ppt-alert-error" role="alert">
          <span>{submitError.message}</span>
        </div>
      )}

      {showJobCard && (
        <section
          className={`ppt-card${display?.tone === 'warning' ? ' ppt-card-warning' : ''}`}
          aria-live="polite"
        >
          <div className="ppt-job-header">
            <div className="ppt-job-summary">
              <div className="ppt-job-status-line">
                <span className={`ppt-badge ppt-badge-${display?.tone || 'working'}`}>
                  {(isPollingPresentationStatus(job?.status) || (!job && checkingStatus)) && (
                    <Loader2 size={13} className="animate-spin" aria-hidden="true" />
                  )}
                  {display ? display.label : '正在读取状态'}
                </span>
                {activeMeta?.slideCount ? (
                  <span className="ppt-meta-text">{activeMeta.slideCount} 页</span>
                ) : null}
                {job?.status === 'COMPLETED' && job.artifact ? (
                  <span className="ppt-meta-text">{formatFileSize(job.artifact.size)}</span>
                ) : null}
              </div>
              {activeMeta?.topic && <p className="ppt-job-topic">{activeMeta.topic}</p>}
            </div>

            <div className="ppt-job-actions">
              {job?.status === 'COMPLETED' && (
                <button
                  type="button"
                  className="ppt-action-btn"
                  disabled={downloading}
                  onClick={onDownloadPptx}
                >
                  {downloading
                    ? <Loader2 size={15} className="animate-spin" aria-hidden="true" />
                    : <Download size={15} aria-hidden="true" />}
                  {downloading ? '正在下载…' : '下载 PPTX'}
                </button>
              )}
              {(job?.status === 'RECONCILING' || isPollingPresentationStatus(job?.status) || Boolean(pollError)) && (
                <button
                  type="button"
                  className="ppt-secondary-btn"
                  disabled={checkingStatus}
                  onClick={onRefreshJob}
                >
                  <RefreshCw size={14} className={checkingStatus ? 'animate-spin' : ''} aria-hidden="true" />
                  {checkingStatus ? '查询中…' : '重新查询'}
                </button>
              )}
              {pollError?.status === 404 && (
                <button type="button" className="ppt-ghost-btn" onClick={onClearActiveJob}>
                  清除任务
                </button>
              )}
            </div>
          </div>

          {display && (
            <p className="ppt-job-detail">
              {job?.status === 'FAILED' ? presentationErrorDetail(job.error_code) : display.detail}
              {job?.error_code && (job.status === 'FAILED' || job.status === 'RECONCILING') && (
                <span className="ppt-error-code">（错误码：{job.error_code}）</span>
              )}
            </p>
          )}

          <p className="ppt-job-id">任务 ID：<code>{jobId}</code></p>

          {pollError && (
            <div className="ppt-alert ppt-alert-error" role="alert">
              <span>{pollError.message}</span>
            </div>
          )}

          {downloadError && (
            <div className="ppt-alert ppt-alert-error" role="alert">
              <span>{downloadError}</span>
            </div>
          )}
        </section>
      )}
    </div>
  );
}
