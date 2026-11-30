import type { DraftArtifact, DraftPaper } from '../types/draftPaper';

export type PreviewFormat = 'docx' | 'pdf';

export function previewArtifact(paper: DraftPaper, id: string): DraftArtifact {
  const artifact = paper.artifacts.find(item => item.artifact_id === id);
  if (!artifact) throw new Error('找不到本次生成的文件，请刷新后查看下载初稿。');
  if (artifact.content_revision !== paper.content?.revision || artifact.status === 'STALE'
    || (artifact.scoring_revision || 0) !== (paper.scoring?.revision || 0) || paper.layout?.selected?.stale)
    throw new Error('试卷已更新，本次文件已过期，请重新生成。');
  if (artifact.status === 'FAILED') throw new Error(artifact.error || '文件生成失败，请重试。');
  return artifact;
}

export async function waitForPreview(initial: DraftPaper, id: string, read: () => Promise<DraftPaper>,
  pause = () => new Promise<void>(resolve => setTimeout(resolve, 1500)), attempts = 120): Promise<DraftPaper> {
  let paper = initial;
  for (let count = 0; count < attempts; count++) {
    const artifact = previewArtifact(paper, id);
    if (artifact.status === 'READY' && artifact.download_url) return paper;
    await pause();
    paper = await read();
  }
  throw new Error('文件仍在处理中，请稍后到“更多 → 下载初稿”查看结果；未自动重新生成。');
}

export class PreviewDownloadError extends Error {
  readonly code: string;
  constructor(message: string, code = '') {
    super(message);
    this.name = 'PreviewDownloadError';
    this.code = code;
  }
}

export async function downloadPreview(
  url: string,
  filename: string,
  readError?: (response: Response) => Promise<string | { message: string; code?: string }>,
) {
  const response = await fetch(url, { signal: AbortSignal.timeout(60000) });
  if (!response.ok) {
    const parsed = readError ? await readError(response) : '下载失败，请点击“下载已有文件”重试。';
    if (typeof parsed === 'string') throw new PreviewDownloadError(parsed);
    throw new PreviewDownloadError(parsed.message, parsed.code || '');
  }
  const blob = await response.blob();
  const objectUrl = URL.createObjectURL(blob);
  const link = document.createElement('a');
  link.href = objectUrl;
  link.download = filename.replace(/[\\/:*?"<>|]/g, '_');
  document.body.append(link);
  link.click();
  link.remove();
  setTimeout(() => URL.revokeObjectURL(objectUrl), 60000);
}
