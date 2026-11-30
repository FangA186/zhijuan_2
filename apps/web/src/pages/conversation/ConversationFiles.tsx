import { useEffect, useRef, useState } from 'react';
import { api } from '../../lib/api';
import type { FileKind, WorkbenchFile, WorkbenchSnapshot } from '../../types/conversation';
import { ConversationStructureSummary } from './ConversationStructureSummary';
import { WorkbenchSelect } from '../../components/WorkbenchSelect';
import { belongsToSession, fileLabel, matchesStructure, preferredFile, previewSource } from './conversationFileSelection';

function trustedUrl(value: string): string {
  const url = new URL(api.resolveTemplateUrl(value));
  const apiOrigin = new URL(api.workbenchUrl(''), window.location.origin).origin;
  if (!['http:', 'https:'].includes(url.protocol) || ![window.location.origin, apiOrigin].includes(url.origin)) {
    throw new Error('文件地址不是当前本机服务，已停止预览');
  }
  return url.toString();
}
function FilePreview({ file }: { file: WorkbenchFile }) {
  const [preview, setPreview] = useState('');
  const [error, setError] = useState('');
  const source = previewSource(file);
  useEffect(() => {
    const controller = new AbortController();
    let objectUrl = '';
    setPreview(''); setError('');
    if (!source || file.status !== 'READY') return;
    void (async () => {
      try {
        const response = await fetch(trustedUrl(source), { signal: controller.signal });
        if (!response.ok) throw new Error(`预览文件读取失败 (${response.status})`);
        const blob = await response.blob();
        if (!['application/pdf', 'image/png', 'image/jpeg'].includes(blob.type)) {
          throw new Error('预览需 PDF 或图片；DOCX 请通过本机转换服务生成 PDF');
        }
        if (controller.signal.aborted) return;
        objectUrl = URL.createObjectURL(blob); setPreview(objectUrl);
      } catch (err) {
        if (!controller.signal.aborted) setError(err instanceof Error ? err.message : '预览失败');
      }
    })();
    return () => { controller.abort(); if (objectUrl) URL.revokeObjectURL(objectUrl); };
  }, [file.id, file.version, source, file.status]);
  if (error) return <p role="alert" className="p-4 text-sm text-rose-700">{error}</p>;
  if (file.status === 'FAILED') return <p role="alert" className="p-4 text-sm text-rose-700">{file.error || '文件生成失败'}</p>;
  if (file.status !== 'READY') return <p className="p-4 text-sm text-slate-500">文件正在生成，尚不可预览。</p>;
  if (!source) return <p className="p-4 text-sm text-slate-500">该文件尚无 PDF 预览，可使用下载链接。</p>;
  if (!preview) return <p role="status" className="p-4 text-sm text-slate-500">正在读取预览…</p>;
  return file.media_type.startsWith('image/')
    ? <img src={preview} alt={file.name} className="w-full object-contain" />
    : <iframe title={`PDF 预览：${file.name}`} src={`/vendor/pdfjs/web/viewer.html?file=${encodeURIComponent(preview)}`}
      className="h-full min-h-[420px] w-full border-0" />;
}
export function ConversationFiles({ snapshot }: { snapshot: WorkbenchSnapshot | null }) {
  const [kind, setKind] = useState<FileKind>('original');
  const [selected, setSelected] = useState('');
  const openedJob = useRef('');
  useEffect(() => {
    const job = snapshot?.workflow?.generation_job_id;
    if (!snapshot || !job || openedJob.current === job || !snapshot.files.some(file => file.kind === 'generated' &&
      file.job_id === job && file.status === 'READY' && belongsToSession(file, snapshot))) return;
    openedJob.current = job; setKind('generated'); setSelected('');
  }, [snapshot?.workflow?.generation_job_id, snapshot?.files]);
  const files = snapshot?.files.filter(file => file.kind === kind && belongsToSession(file, snapshot)) || [];
  const structure = snapshot?.structure;
  const file = files.find(item => item.id === selected) || preferredFile(files, structure, snapshot);
  const mismatched = Boolean(file && file.source_purpose !== 'supplementary' && kind !== 'generated' && structure && !matchesStructure(file, structure));
  return <section aria-label="试卷文件" className="flex h-full min-h-0 flex-col overflow-y-auto bg-slate-100">
    <div className="shrink-0 border-b border-slate-200 bg-white p-4">
      <div className="flex items-center justify-between gap-2">
        <h2 className="text-sm font-semibold text-slate-900">文件与原卷对照</h2>
        <span className="text-xs text-slate-500">{structure ? `已保存结构 v${structure.version}` : '结构待提取'}</span>
      </div>
      <div role="tablist" aria-label="文件类别" className="mt-3 flex rounded-xl bg-slate-100 p-1">
        {(['original', 'blank', 'generated'] as const).map(value => <button key={value} type="button" role="tab"
          aria-selected={kind === value} onClick={() => { setKind(value); setSelected(''); }}
          className={`flex-1 rounded-lg px-2 py-2 text-xs ${kind === value ? 'bg-white font-semibold text-indigo-700 shadow-sm' : 'text-slate-500'}`}>
          {{ original: '原卷', blank: '空白模板', generated: '生成试卷' }[value]}</button>)}
      </div>
      {structure && kind === 'blank' && !mismatched && <ConversationStructureSummary
        key={`${structure.template_id}:${structure.version}`} structure={structure} taskComplete={snapshot?.task?.status === 'COMPLETED'} />}
      {kind === 'blank' && <p className="mt-2 text-xs leading-5 text-slate-500">空白模板仅含结构，并非成卷。{snapshot?.capabilities?.generation_reason || '出卷还需当前会话规格、模板确认及规划就绪。'}</p>}
      {files.length > 1 && <WorkbenchSelect ariaLabel="选择预览文件" value={file?.id || ''} compact className="mt-3"
        options={files.map(item => ({ value: item.id, label: fileLabel(item, structure, snapshot) }))}
        onChange={setSelected} />}
      {file && <div className="mt-3 flex flex-wrap items-center justify-between gap-2 text-xs">
        <span className="min-w-0 break-words text-slate-500">{fileLabel(file, structure, snapshot)}</span>
        {file.status === 'READY' && file.download_url && <DownloadLink file={file} />}
      </div>}
      {mismatched && <p role="status" className="mt-2 break-words text-xs text-amber-700">当前预览为{file?.template_id ? '历史模板或版本' : '来源未确认的文件'}，与已保存结构（模板 {structure!.template_id.slice(0, 8)} · v{structure!.version}）不对应。切回当前模板可查看结构摘要。</p>}
    </div>
    <div className="min-h-[420px] flex-1 shrink-0 overflow-auto">
      {file ? <FilePreview key={`${snapshot?.session_id}:${file.id}`} file={file} />
        : <div className="flex h-full min-h-72 flex-col items-center justify-center px-6 text-center text-sm text-slate-500">
          <p className="mb-2 font-medium text-slate-700">{{ original: '上传参考卷后在这里对照原件', blank: '结构确认后展示空白 PDF / DOCX', generated: '生成的试卷文件将在这里展示', layout_preview: '版式预览候选仅供教师核对' }[kind]}</p>
          <p>预览、翻页和下载不会调用模型。</p>
        </div>}
    </div>
  </section>;
}
function DownloadLink({ file }: { file: WorkbenchFile }) {
  try {
    return <a href={trustedUrl(file.download_url!)} download={file.name} className="rounded-lg border px-3 py-1.5 text-indigo-700">下载</a>;
  } catch { return <span className="text-rose-700">下载地址不可用</span>; }
}
