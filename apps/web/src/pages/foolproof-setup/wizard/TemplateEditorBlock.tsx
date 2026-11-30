import React, { useState } from 'react';
import { MathRenderer } from '../../../lib/math';
import { api } from '../../../lib/api';
import type { TemplateBlock } from '../../../types/templateDocument';
import type { QuestionImageTarget } from '../../../lib/templateDocumentImageOperations';

interface Props {
  block: TemplateBlock; templateId: string; assetUrls?: Record<string, string>; disabled?: boolean;
  currentQuestionId?: string; questionTargets?: QuestionImageTarget[]; onMoveImage?: (targetQuestionId: string) => void;
  canMoveImageUp?: boolean; canMoveImageDown?: boolean; onReorderImage?: (offset: -1 | 1) => void;
  onChange: (patch: Partial<TemplateBlock>) => void;
  onSource: (assetId: string | null, page: number | null) => void;
  onComposition: (active: boolean) => void;
}

export const TemplateEditorBlock: React.FC<Props> = ({ block, templateId, assetUrls = {}, disabled, currentQuestionId,
  questionTargets = [], onMoveImage, canMoveImageUp, canMoveImageDown, onReorderImage, onChange, onSource, onComposition }) => {
  const [editing, setEditing] = useState(false);
  const [moveOpen, setMoveOpen] = useState(false);
  const source = block.source_anchor;
  const sourceAsset = source?.asset_id || (block.type === 'image' ? block.asset_id || null : null);
  const sourceLink = sourceAsset ? <button type="button" onClick={event => { event.stopPropagation(); onSource(sourceAsset, source?.page ?? null); }} className="rounded px-1 text-[11px] text-indigo-700 underline focus-visible:outline focus-visible:outline-2 focus-visible:outline-indigo-600">定位原件{source?.page ? `第${source.page}页` : ''}</button> : null;
  const moveTargets = questionTargets.filter(target => target.id !== currentQuestionId);
  if (block.type === 'table') return <div className="relative my-2 overflow-x-auto" onClick={() => setEditing(true)}>
    <table className="w-full border-collapse text-sm"><tbody>{(block.rows || []).map((row, ri) => <tr key={ri}>{row.map((cell, ci) => <td key={ci} className="border border-slate-300 p-1.5">
      {editing && !disabled ? <input aria-label={`表格第${ri + 1}行第${ci + 1}列`} value={cell} onCompositionStart={() => onComposition(true)} onCompositionEnd={() => onComposition(false)} onChange={event => onChange({ rows: (block.rows || []).map((cells, r) => cells.map((value, c) => r === ri && c === ci ? event.target.value : value)) })} className="w-full min-w-16 bg-transparent outline-indigo-400" /> : cell}
    </td>)}</tr>)}</tbody></table>
    {editing && <button type="button" className="mt-1 text-xs text-slate-500" onClick={event => { event.stopPropagation(); setEditing(false); }}>完成表格编辑</button>}
    {sourceLink && <div className="mt-1">{sourceLink}</div>}
  </div>;
  if (block.type === 'image' && block.asset_id) return <figure className="my-3 min-w-0 max-w-full">
    <img className="max-h-80 max-w-full object-contain" src={api.resolveTemplateUrl(assetUrls[block.asset_id] || api.templateAssetUrl(templateId, block.asset_id))} alt={block.text || '原卷配图'} />
    <figcaption className="flex flex-wrap items-center gap-2 text-xs text-slate-500">原卷配图 · {source?.page ? `第 ${source.page} 页` : '来源页待核对'}{sourceLink}</figcaption>
    {currentQuestionId && (onReorderImage || (onMoveImage && moveTargets.length > 0)) &&
      <div className="mt-2 flex flex-wrap items-center gap-2 text-xs">
        {onReorderImage && <><button type="button" aria-label="图片上移" disabled={!canMoveImageUp} onClick={() => onReorderImage(-1)} className="rounded border px-2 py-1 disabled:opacity-40">图片上移</button>
          <button type="button" aria-label="图片下移" disabled={!canMoveImageDown} onClick={() => onReorderImage(1)} className="rounded border px-2 py-1 disabled:opacity-40">图片下移</button></>}
        {onMoveImage && moveTargets.length > 0 && (!moveOpen
          ? <button type="button" aria-expanded="false" onClick={() => setMoveOpen(true)} className="rounded border px-2 py-1 text-indigo-700">移动到题目</button>
          : <select autoFocus aria-label="移动图片到题目" value="" onChange={event => {
            if (event.target.value) { onMoveImage(event.target.value); setMoveOpen(false); }
          }} className="max-w-full rounded border bg-white px-2 py-1">
            <option value="">选择目标题目</option>
            {moveTargets.map(target => <option key={target.id} value={target.id}>{target.label}</option>)}
          </select>)}
      </div>}
  </figure>;
  const formula = block.text || '';
  const wrapLongText = block.type === 'text' || block.type === 'source';
  const rendered = block.type === 'math'
    ? [{ type: 'math', latex: formula }]
    : [{ type: 'text', text: block.text || '' }];
  return <div className={`group relative my-1 rounded px-1 py-0.5 hover:bg-indigo-50/50 ${wrapLongText ? 'min-w-0 max-w-full' : ''}`}>
    {editing && !disabled ? <textarea autoFocus aria-label={block.type === 'math' ? '编辑公式' : '编辑试卷内容'} value={block.type === 'math' ? formula : block.text || ''}
      onCompositionStart={() => onComposition(true)} onCompositionEnd={() => onComposition(false)}
      onChange={event => onChange({ text: event.target.value })} onBlur={() => { setEditing(false); onComposition(false); }}
      className="min-h-12 w-full min-w-0 max-w-full resize-y rounded border border-indigo-300 bg-white p-2 text-[15px] leading-7 outline-none focus:ring-2 focus:ring-indigo-200" />
      : <button type="button" disabled={disabled} onClick={() => setEditing(true)} className={`block w-full cursor-text text-left text-[15px] leading-7 text-slate-800 disabled:cursor-default ${wrapLongText ? 'min-w-0 max-w-full [overflow-wrap:anywhere]' : ''}`}>
        {block.type === 'source' && !block.text ? <span className="text-xs text-amber-700">待核对原文块</span> : <MathRenderer content={rendered as never} className={wrapLongText ? '[overflow-wrap:anywhere]' : ''} />}
      </button>}
    {editing && block.type === 'math' && <div className="rounded border border-slate-200 bg-slate-50 px-2 py-1" aria-label="公式预览"><MathRenderer content={rendered as never} /></div>}
    {sourceLink && <div className="mt-1">{sourceLink}</div>}
  </div>;
};
