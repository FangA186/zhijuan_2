import { WorkbenchDialog } from './WorkbenchDialog';
import { useEffect, useRef, useState } from 'react';
import { Eye, Library, X } from 'lucide-react';
import type { useConversation } from './useConversation';
import type { WorkbenchFile } from '../../types/conversation';
import { FilePreviewModal } from './FilePreviewModal';
import { WorkbenchSelect } from '../../components/WorkbenchSelect';
import { formatFileSize } from '../../lib/fileSize';
import './referenceLibrary.css';

type State = ReturnType<typeof useConversation>;
type Paper = {id: string; year: string; subject: string; regions: string[]; name: string; size: number};
type Results = {years: string[]; subjects: string[]; regions: string[]; total: number; items: Paper[]};
const endpoint = '/v1/workbench/reference-library';

function toWorkbenchFile(paper: Paper): WorkbenchFile {
  const isPdf = /\.pdf$/i.test(paper.name);
  const isDocx = /\.docx?$/i.test(paper.name);
  const isImage = /\.(png|jpe?g|webp)$/i.test(paper.name);
  const mediaType = isPdf ? 'application/pdf' :
    isDocx ? 'application/vnd.openxmlformats-officedocument.wordprocessingml.document' :
    isImage ? (paper.name.endsWith('.png') ? 'image/png' : 'image/jpeg') : 'application/octet-stream';
  const url = `${endpoint}/${encodeURIComponent(paper.id)}`;
  return { id: paper.id, kind: 'original', name: paper.name, version: null, status: 'READY',
    media_type: mediaType, preview_url: url, download_url: url };
}

export function ReferenceLibraryPicker({state, compact=false}: {state: State; compact?: boolean}) {
  const [open, setOpen] = useState(false);
  const enabled = state.role === 'teacher' && !state.busy && state.snapshot?.capabilities.can_upload;
  return <>
    <button type="button" className={compact ? 'wb-icon-button' : 'requirements-source'} disabled={!enabled}
      aria-label="从试卷库选择" title={enabled ? '从试卷库选择' : '仅在教师可添加附件时开放'} onClick={() => setOpen(true)}>
      <Library size={18}/>{!compact && <span>从试卷库选择　→</span>}
    </button>
    {open && enabled && <LibraryDialog state={state} close={() => setOpen(false)}/>}
  </>;
}

export function LibraryDialog({state, close}: {state: State; close: () => void}) {
  const download = useRef<AbortController | null>(null);
  const [query, setQuery] = useState('');
  const [filters, setFilters] = useState({year: '', subject: '', region: ''});
  const [offset, setOffset] = useState(0);
  const [result, setResult] = useState<Results>();
  const [selected, select] = useState<Paper>();
  const [reading, setReading] = useState(false);
  const [error, setError] = useState('');
  const [retry, setRetry] = useState(0);
  const [previewPaper, setPreviewPaper] = useState<Paper | null>(null);

  useEffect(() => () => download.current?.abort(), []);
  useEffect(() => {
    const controller = new AbortController();
    setResult(undefined); select(undefined); setError('');
    const timer = window.setTimeout(async () => {
      try {
        const params = new URLSearchParams({...filters, q: query, offset: String(offset)});
        const response = await fetch(endpoint + '?' + params, {signal: controller.signal});
        if (!response.ok) throw new Error();
        const data: Results = await response.json();
        if (!controller.signal.aborted) setResult(data);
      } catch {
        if (!controller.signal.aborted) setError('试卷目录读取失败，请重试。');
      }
    }, 150);
    return () => { clearTimeout(timer); controller.abort(); };
  }, [filters, query, offset, retry]);

  const replaced = state.files.filter(file => state.uploadPurposeForFile(file) === 'template');
  async function apply() {
    if (!selected || reading) return;
    const controller = new AbortController();
    download.current = controller;
    setReading(true); setError('');
    try {
      const response = await fetch(endpoint + '/' + selected.id, {signal: controller.signal});
      if (!response.ok) throw new Error((await response.json()).detail);
      const blob = await response.blob();
      if (controller.signal.aborted) return;
      const file = new File([blob], selected.name, {type: blob.type});
      state.markLibraryTemplate(file);
      state.setFiles(previous => [...previous.filter(f => !replaced.includes(f)), file]);
      close();
    } catch (cause) {
      if (!controller.signal.aborted) {
        setError(cause instanceof Error ? cause.message : '读取失败，请重试。');
        setReading(false);
      }
    }
  }

  return <WorkbenchDialog className="library-dialog" title="我的试卷库" close={close}>
    <header className="draft-dialog-heading"><h2>我的试卷库</h2><button type="button" aria-label="关闭试卷库" data-dismiss><X size={18}/></button></header>
    <fieldset disabled={reading}>
      <input autoFocus aria-label="搜索试卷" placeholder="搜索文件名或分类，如「天津 数学」" value={query}
        maxLength={160} onChange={e => { setQuery(e.target.value); setOffset(0); }}/>
      <div className="library-filters">
        {([['year', '年份', 'years'], ['subject', '学科', 'subjects'], ['region', '地区', 'regions']] as const)
          .map(([key, title, options]) => <label key={key}>{title}
            <WorkbenchSelect ariaLabel={`试卷${title}`} value={filters[key]} disabled={reading}
              options={[{ value: '', label: `全部${title}` }, ...[...new Set([...(result?.[options] || []), filters[key]].filter(Boolean))].map(value => ({ value, label: value }))]}
              onChange={value => { setFilters({ ...filters, [key]: value }); setOffset(0); }} />
          </label>)}
      </div>
      <div className="library-results">
        {result?.items.map(p => <div key={p.id} className="library-row">
          <label className="library-row-label">
            <input type="radio" name="paper" checked={selected?.id === p.id} onChange={() => select(p)}/>
            <span className="library-row-info">
              <strong>{p.name}</strong>
              <small>{[p.year, p.subject, p.regions.join('、'), formatFileSize(p.size)].filter(Boolean).join(' · ')}</small>
            </span>
          </label>
          <button type="button" className="library-preview-btn" title={`预览 ${p.name}`}
            onClick={e => { e.preventDefault(); e.stopPropagation(); setPreviewPaper(p); }}>
            <Eye size={14}/><span>预览</span>
          </button>
        </div>)}
        {!result && !error && <p>正在读取试卷目录…</p>}
        {result?.total === 0 && <p>没有匹配的试卷，请调整关键词或分类。</p>}
      </div>
      {result && <div className="library-paging"><span>共 {result.total} 份{result.total > 0 && ' · ' + (offset + 1) + '–' + (offset + result.items.length)}</span>
        <button disabled={!offset} onClick={() => setOffset(offset - 30)}>上一页</button>
        <button disabled={offset + 30 >= result.total} onClick={() => setOffset(offset + 30)}>下一页</button></div>}
    </fieldset>
    {error && <p role="alert">{error} <button onClick={() => setRetry(v => v + 1)}>重新读取</button></p>}
    {selected && replaced.length > 0 && <p className="library-replace-hint" title={`将替换待发送的参考卷：${replaced.map(f => f.name).join('、')}`}>将替换待发送的参考卷：{replaced.map(f => f.name).join('、')}</p>}
    <footer><button className="draft-primary" disabled={!selected || reading} onClick={apply}>{reading ? '正在读取…' : replaced.length ? '替换待发送参考卷' : '添加为参考卷'}</button></footer>
    {previewPaper && <FilePreviewModal file={toWorkbenchFile(previewPaper)} onClose={() => setPreviewPaper(null)}/>}
  </WorkbenchDialog>;
}
