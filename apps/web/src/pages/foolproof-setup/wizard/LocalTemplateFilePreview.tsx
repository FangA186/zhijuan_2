import React, { useEffect, useRef, useState } from 'react';
import { createPortal } from 'react-dom';
import { api } from '../../../lib/api';

export const LocalTemplateFilePreview: React.FC<{ files: File[] }> = ({ files }) => {
  const [preview, setPreview] = useState<{ name: string; url: string; image: boolean } | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');
  const dialog = useRef<HTMLDialogElement>(null);
  const attempt = useRef(0);
  useEffect(() => {
    attempt.current += 1;
    setPreview(null); setBusy(false); setError('');
    return () => { attempt.current += 1; };
  }, [files]);
  useEffect(() => {
    if (preview) dialog.current?.showModal();
    return () => { if (preview) URL.revokeObjectURL(preview.url); };
  }, [preview]);
  const open = async (file: File) => {
    if (!/\.(pdf|docx|png|jpe?g)$/i.test(file.name)) { setError('仅支持 PDF、DOCX 和图片预览'); return; }
    const current = ++attempt.current;
    setBusy(true); setError('');
    try {
      const image = /\.(png|jpe?g)$/i.test(file.name);
      const blob = /\.docx$/i.test(file.name) ? await api.previewTemplateFile(file) : file;
      if (attempt.current !== current) return;
      setPreview({ name: file.name, url: URL.createObjectURL(blob), image });
    } catch (err) {
      if (attempt.current === current) setError(err instanceof Error ? err.message : '预览失败，请重试');
    } finally { if (attempt.current === current) setBusy(false); }
  };
  if (!files.length) return null;
  return <div className="space-y-2">
    {files.map((file, index) => <div key={`${file.name}:${file.lastModified}`} className="flex min-w-0 items-center justify-between gap-3 rounded-lg border bg-white p-3">
      <p className="min-w-0 break-words text-xs text-slate-700">{index + 1}. {file.name}</p>
      <button type="button" disabled={busy || file.size > 50 * 1024 * 1024 || !/\.(pdf|docx|png|jpe?g)$/i.test(file.name)} onClick={() => void open(file)} className="shrink-0 rounded-lg border border-indigo-200 px-3 py-2 text-xs font-semibold text-indigo-700 disabled:opacity-50">{busy ? '准备预览…' : '预览参考卷'}</button>
    </div>)}
    {error && <p role="alert" className="text-xs text-rose-700">{error}</p>}
    {preview && createPortal(<dialog ref={dialog} aria-label={`参考卷预览：${preview.name}`} onCancel={() => setPreview(null)} className="m-auto h-[90dvh] w-[96vw] max-w-5xl rounded-xl border bg-white p-0 shadow-xl backdrop:bg-slate-950/50">
      <div className="flex items-center justify-between gap-3 border-b p-3">
        <h2 className="min-w-0 break-words text-sm font-semibold">{preview.name}</h2>
        <button type="button" onClick={() => { dialog.current?.close(); setPreview(null); }} className="shrink-0 rounded-lg border px-3 py-2 text-sm">关闭预览</button>
      </div>
      {preview.image ? <img src={preview.url} alt={`参考卷预览 ${preview.name}`} className="h-[calc(90dvh-5rem)] w-full object-contain" />
        : <iframe src={preview.url} title={`参考卷预览 ${preview.name}`} className="h-[calc(90dvh-5rem)] w-full border-0" />}
    </dialog>, document.body)}
  </div>;
};
