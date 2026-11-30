import React, { useId, useRef, useState } from 'react';
import { FileUp, LoaderCircle, Upload } from 'lucide-react';
import { api } from '../../../lib/api';
import type { ExamSpec } from '../../../types/spec';
import type { RegionCatalog, RegionSelection, TemplateUploadPayload } from '../../../types/regionalTemplate';
import type { TemplateUploadAccepted } from '../../../types/templateDocument';
import { RegionPair } from './RegionSelectors';
import { LocalTemplateFilePreview } from './LocalTemplateFilePreview';

interface Props {
  spec: ExamSpec; target: RegionSelection | null; catalog: RegionCatalog | null;
  onParseStarted: (job: TemplateUploadAccepted) => void;
}

export const TemplateUploadPanel: React.FC<Props> = ({ spec, target, catalog, onParseStarted }) => {
  const filePickerId = useId();
  const [files, setFiles] = useState<File[]>([]);
  const [sourceProvince, setSourceProvince] = useState('');
  const [sourceCity, setSourceCity] = useState('');
  const [busy, setBusy] = useState(false);
  const [unknown, setUnknown] = useState(false);
  const [retryable, setRetryable] = useState(false);
  const [message, setMessage] = useState('');
  const requestKey = useRef<string>(''); const requestSignature = useRef<string>('');
  const curriculum = {
    textbook_id: spec.material_id || undefined, subject: spec.subject_label || spec.subject_code,
    grade: spec.grade_label, volume: spec.module || undefined,
  };
  const setFilesChecked = (selected: File[]) => {
    setFiles(selected); setMessage(''); setRetryable(false); setUnknown(false);
    requestKey.current = ''; requestSignature.current = '';
    const validType = selected.every(file => /\.(pdf|docx|png|jpe?g)$/i.test(file.name));
    const validSize = selected.length <= 10 && selected.every(file => file.size <= 50 * 1024 * 1024) && selected.reduce((sum, file) => sum + file.size, 0) <= 50 * 1024 * 1024;
    if (!validType) setMessage('仅支持 PDF、DOCX、PNG、JPG 图片；多图按所选顺序上传。');
    else if (!validSize) setMessage('最多上传 10 个文件；单个不超过 50 MB，总计不超过 50 MB。');
  };
  const upload = async () => {
    if (!target || !spec.material_id || !spec.module || !files.length || busy || unknown || message) return;
    setBusy(true); setMessage(''); setRetryable(false);
    try {
      const payload: TemplateUploadPayload = {
        target_region: target,
        source_region: sourceProvince && sourceCity && catalog ? { province_code: sourceProvince, city_code: sourceCity, data_version: catalog.data_version } : null,
        curriculum, purpose: spec.purpose,
      };
      const signature = JSON.stringify({ names: files.map(file => [file.name, file.size, file.lastModified]), payload });
      if (!requestKey.current || requestSignature.current !== signature) { requestKey.current = crypto.randomUUID(); requestSignature.current = signature; }
      const job = await api.uploadTemplate(files, payload, requestKey.current);
      try { localStorage.setItem('zhijuan_uploaded_template_id', job.template_id); } catch { /* server task remains open */ }
      requestKey.current = ''; requestSignature.current = '';
      setMessage('原件已保存，正在进行异步解析。');
      onParseStarted(job);
    } catch (error) {
      const knownResponse = typeof error === 'object' && error !== null && 'status' in error;
      setUnknown(!knownResponse);
      setRetryable(knownResponse);
      setMessage(`模板上传${knownResponse ? '失败' : '结果未知'}：${error instanceof Error ? error.message : '请核对状态，避免重复上传'}`);
    } finally { setBusy(false); }
  };

  return <section className="space-y-4 rounded-2xl border border-slate-200 bg-white p-4 sm:p-5">
    <div className="flex items-center gap-2">
      <h3 className="text-sm font-semibold text-slate-900">上传本次参考卷</h3>
      <span className="rounded-full bg-indigo-50 px-2 py-0.5 text-[10px] font-semibold text-indigo-700">必填</span>
    </div>
    <label className="relative flex cursor-pointer flex-col gap-4 rounded-xl border-2 border-dashed border-indigo-200 bg-indigo-50/40 p-4 transition hover:border-indigo-400 hover:bg-indigo-50/80 focus-within:border-indigo-500 focus-within:ring-2 focus-within:ring-indigo-500/30 sm:flex-row sm:items-center sm:p-5">
      <input type="file" multiple accept=".pdf,.docx,.png,.jpg,.jpeg" aria-label="选择参考卷文件"
        aria-describedby={`${filePickerId}-help`} onChange={event => setFilesChecked(Array.from(event.target.files || []))}
        className="absolute inset-0 z-10 h-full w-full cursor-pointer opacity-0" />
      <div aria-hidden="true" className="flex h-12 w-12 shrink-0 items-center justify-center rounded-xl border border-indigo-100 bg-white text-indigo-600 shadow-sm">
        <FileUp className="h-6 w-6" />
      </div>
      <div className="min-w-0 flex-1 space-y-1.5">
        <p className="text-sm font-semibold text-slate-900">{files.length ? `已选择 ${files.length} 个文件` : '选择参考卷'}</p>
        <p id={`${filePickerId}-help`} className="text-xs leading-relaxed text-slate-600">PDF、DOCX 或 PNG / JPG 图片；最多 10 个文件，单个 ≤ 50 MB，总计 ≤ 50 MB。多图按所选顺序上传。</p>
      </div>
      <span aria-hidden="true" className="inline-flex shrink-0 items-center justify-center rounded-lg border border-indigo-200 bg-white px-3 py-2 text-xs font-semibold text-indigo-700 shadow-sm">{files.length ? '重新选择文件' : '选择文件'}</span>
    </label>
    {!!files.length && <p className="break-words text-xs text-slate-600">{files.map(file => file.name).join('、')}</p>}
    <LocalTemplateFilePreview files={files} />
    <button type="button" onClick={upload} disabled={!target || !spec.material_id || !spec.module || !files.length || busy || unknown || !!message}
      className="inline-flex w-full items-center justify-center gap-2 rounded-xl bg-indigo-600 px-4 py-2.5 text-sm font-semibold text-white shadow-sm transition hover:bg-indigo-700 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-indigo-600 disabled:cursor-not-allowed disabled:bg-slate-200 disabled:text-slate-500 disabled:shadow-none sm:w-auto">
      {busy ? <LoaderCircle aria-hidden="true" className="h-4 w-4 animate-spin" /> : <Upload aria-hidden="true" className="h-4 w-4" />}
      {unknown ? '上传结果未知，已暂停重发' : busy ? '正在上传并保存原件…' : '上传并解析保存'}
    </button>
    {!target && !!files.length && <p className="text-xs text-amber-800">文件已选中并可本地预览；请选择下方省市后才能上传保存。</p>}
    {(!spec.material_id || !spec.module) && !!files.length && <p className="text-xs text-amber-800">请选择教材版本与册次后才能上传保存。</p>}
    {unknown && <button type="button" onClick={() => { setUnknown(false); setMessage(''); }} className="text-left text-xs text-amber-800 underline">确认重新发起上传（可能另存一份）</button>}
    {retryable && <button type="button" onClick={() => setMessage('')} className="text-left text-xs text-indigo-700 underline">修正教材条件后，使用已选文件重试上传</button>}
    <RegionPair label="原卷来源地区（可选；未知时留空）" optional catalog={catalog} province={sourceProvince} city={sourceCity}
      onProvince={value => { setSourceProvince(value); setSourceCity(''); }} onCity={setSourceCity} />
    {message && <p role="status" className="break-words text-xs text-slate-700">{message}</p>}
  </section>;
};
