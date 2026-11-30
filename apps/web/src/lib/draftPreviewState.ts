import type { DraftPaper } from '../types/draftPaper';
import type { PreviewFormat } from './draftPreview';

export interface PreviewState {
  status: 'EMPTY' | 'QUEUED' | 'BUILDING' | 'READY' | 'FAILED' | 'STALE' | 'REVIEW';
  message: string;
  url?: string;
  source?: 'artifact' | 'layout';
}

export interface PreviewTask { stage?: string; status?: string }

export function draftPreviewState(paper: DraftPaper, format: PreviewFormat, task?: PreviewTask): PreviewState {
  // The server returns newest first. Never hide a failed/newer build behind an older success.
  const file = paper.artifacts.find(item => item.kind === 'student_' + format && !item.confirmation_id);
  if (file) {
    if (file.status === 'STALE' || file.content_revision !== paper.content?.revision
      || (file.scoring_revision || 0) !== (paper.scoring?.revision || 0) || paper.layout?.selected?.stale)
      return { status: 'STALE', message: '内容、分值或版式已更新，请重新生成。' };
    if (file.status === 'FAILED') return { status: 'FAILED', message: file.error || '生成失败，请重试。' };
    if (file.status === 'READY') return file.download_url
      ? { status: 'READY', message: '已生成，可直接下载。', url: file.download_url, source: 'artifact' }
      : { status: 'REVIEW', message: '文件缺少下载地址，请刷新状态后重试。' };
    if (task?.stage === 'artifacts' && ['FAILED', 'PARTIAL_FAILED', 'CANCELLED', 'RECONCILING'].includes(task.status || ''))
      return { status: 'REVIEW', message: '文件任务已中断或结果待核对，请刷新状态；不会自动重发。' };
    return { status: file.status, message: file.status === 'QUEUED' ? '已排队，等待生成。' : '正在生成文件…' };
  }
  const job = paper.layout?.job;
  if (!job) return { status: 'EMPTY', message: '尚未生成。' };
  if (job.content_revision !== paper.content?.revision)
    return { status: 'STALE', message: '参考版式预览已过期，请到版式设置重新生成。' };
  if (job.status === 'FAILED') return { status: 'FAILED', message: job.error || '参考版式生成失败。' };
  if (job.status === 'RECONCILING') return { status: 'REVIEW', message: '版式任务结果待核对，请到版式设置查看。' };
  if (['QUEUED', 'RUNNING'].includes(job.status)) return { status: job.status === 'QUEUED' ? 'QUEUED' : 'BUILDING', message: '参考版式正在生成…' };
  if (job.status !== 'COMPLETED') return { status: 'REVIEW', message: '版式任务未完成，请到版式设置查看。' };
  if (job.renderer_current !== true) return { status: 'STALE', message: '排版器已更新，请到版式设置刷新预览。' };
  const preview = job.previews.find(item => item.format === format);
  return preview ? { status: 'READY', source: 'layout', url: preview.url,
    message: '参考版式候选文件，仍需核对并采用；不代表已定稿。' }
    : { status: 'EMPTY', message: '尚未生成此格式。' };
}
