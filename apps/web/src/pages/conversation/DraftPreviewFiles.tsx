import { useEffect, useState } from 'react';
import { api } from '../../lib/api';
import { downloadPreview, type PreviewFormat } from '../../lib/draftPreview';
import { draftPreviewState, type PreviewTask } from '../../lib/draftPreviewState';
import type { DraftPaper } from '../../types/draftPaper';

export function DraftPreviewFiles({ paper, refresh, task }: { paper: DraftPaper; refresh: () => Promise<void>; task?: PreviewTask }) {
  const [error, setError] = useState('');
  const [downloading, setDownloading] = useState(false);
  const states = (['docx', 'pdf'] as const).map(format => ({ format, ...draftPreviewState(paper, format, task) }));
  const pending = states.some(item => ['QUEUED', 'BUILDING'].includes(item.status));
  useEffect(() => {
    if (!pending) return;
    let cancelled = false;
    let timer: ReturnType<typeof setTimeout>;
    const poll = async () => {
      await refresh();
      if (!cancelled) timer = setTimeout(() => void poll(), 2500);
    };
    timer = setTimeout(() => void poll(), 2500);
    return () => { cancelled = true; clearTimeout(timer); };
  }, [pending, refresh]);
  const download = async (format: PreviewFormat, url: string, source?: string) => {
    if (downloading) return;
    setDownloading(true); setError('');
    try {
      await downloadPreview(api.resolveTemplateUrl(url), `${paper.content?.title || '试卷'}_${source === 'layout' ? '参考版式预览' : '初稿'}_v${paper.content?.revision}.${format}`);
    } catch (cause) { setError(cause instanceof Error ? cause.message : '下载失败，请重试。'); }
    finally { setDownloading(false); }
  };
  return <div className="space-y-3 border-t border-zinc-200 pt-4" aria-label="已有预览文件">
    {states.map(item => <div key={item.format} className="flex flex-wrap items-center justify-between gap-2 text-sm">
      <p role="status" className="min-w-0 break-words"><strong>{item.format === 'docx' ? 'Word' : 'PDF'}：</strong>{item.message}</p>
      {item.url && <button type="button" className="draft-secondary" disabled={downloading}
        onClick={() => void download(item.format, item.url!, item.source)}>下载已有 {item.format === 'docx' ? 'Word' : 'PDF'}</button>}
    </div>)}
    <button type="button" className="draft-secondary" onClick={() => void refresh()}>刷新文件状态</button>
    {error && <p role="alert" className="text-sm text-red-700">{error}</p>}
  </div>;
}
