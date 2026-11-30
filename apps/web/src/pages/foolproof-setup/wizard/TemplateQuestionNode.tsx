import React from 'react';
import type { TemplateDocument, TemplateQuestion } from '../../../types/templateDocument';
import { canSplitQuestion, updateBlock, updateQuestion } from '../../../lib/templateDocumentOperations';
import { movePublicImageToQuestion, movePublicImageWithinQuestion, type QuestionImageTarget } from '../../../lib/templateDocumentImageOperations';
import { TemplateEditorBlock } from './TemplateEditorBlock';

interface Props {
  question: TemplateQuestion; index: number; sectionId: string; sectionTitle: string; document: TemplateDocument; assetUrls?: Record<string, string>; selected: Set<string>;
  siblingCount: number; onReorder: (id: string, offset: number) => void;
  onSelect: (id: string) => void; onChange: (document: TemplateDocument) => void; onPatch: (id: string, patch: Partial<TemplateQuestion>) => void;
  onMove: (id: string, sectionId: string) => void; onDelete: (id: string) => void; onLocate: (assetId: string | null, page: number | null) => void;
  onComposition: (active: boolean) => void; onSplit: (id: string) => void;
  questionTargets?: QuestionImageTarget[];
  onLocateMaterial?: (materialId: string) => void;
}

const kinds = [
  { value: '', label: '题型待核对' }, { value: 'single_choice', label: '单项选择' },
  { value: 'multiple_choice', label: '多项选择' }, { value: 'true_false', label: '判断' },
  { value: 'fill_blank', label: '填空' }, { value: 'solution', label: '解答' },
  { value: 'short_answer', label: '简答' }, { value: 'essay', label: '作文' },
  { value: 'material_group', label: '材料题组' },
];

export const TemplateQuestionNode: React.FC<Props> = props => {
  const { question, index, sectionId, sectionTitle, document, selected, onSelect, onChange, onPatch, onMove, onDelete, onLocate, onComposition, onSplit } = props;
  const active = selected.has(question.id);
  const materials = document.sections.find(section => section.id === sectionId)?.materials || [];
  const splitAllowed = canSplitQuestion(document, question.id);
  const addMaterial = () => {
    const id = crypto.randomUUID();
    const withMaterial = updateQuestion(document, question.id, { material_ids: [...question.material_ids, id] });
    const sections = withMaterial.sections.map(section => section.id === sectionId ? {
      ...section, materials: [...section.materials, { id, blocks: [{ id: crypto.randomUUID(), type: 'text' as const, origin: 'teacher' as const, text: '', source_anchor: null, source_ids: [] }] }],
    } : section);
    onChange({ ...withMaterial, sections });
  };
  const imageMoveProps = (block: TemplateQuestion['blocks'][number], ownerBlocks: TemplateQuestion['blocks']) => {
    if (block.type !== 'image' || !block.asset_id ||
      (block.source_ids || []).some(id => document.source_handling.find(row => row.source_id === id)?.disposition !== 'document')) return {};
    const index = ownerBlocks.indexOf(block);
    return { currentQuestionId: question.id, questionTargets: props.questionTargets || [],
      onMoveImage: (targetId: string) => onChange(movePublicImageToQuestion(document, block.id, targetId)),
      canMoveImageUp: index > 0, canMoveImageDown: index >= 0 && index < ownerBlocks.length - 1,
      onReorderImage: (offset: -1 | 1) => onChange(movePublicImageWithinQuestion(document, block.id, offset)) };
  };
  return <article className={`my-3 border-l-2 pl-3 ${active ? 'border-indigo-400' : 'border-transparent'}`}>
    <div className="flex flex-wrap items-baseline gap-2 text-[15px] leading-7">
      <button type="button" aria-label={`${active ? '取消选择' : '选择'}${sectionTitle}${question.number_label || `${index + 1}题`}`} aria-pressed={active} onClick={() => onSelect(question.id)} className="font-semibold text-slate-900 underline-offset-2 hover:underline focus-visible:outline focus-visible:outline-2 focus-visible:outline-indigo-600">
        {question.number_label || `${index + 1}.`}
      </button>
      <span className="text-xs text-slate-500">{question.score_x100 == null ? '（分值待核对）' : `（${question.score_x100 / 100}分）`}</span>
      {question.blocks.map(block => <TemplateEditorBlock key={block.id} block={block} templateId={document.template_id} assetUrls={props.assetUrls} onChange={patch => onChange(updateBlock(document, block.id, patch))} onSource={onLocate} onComposition={onComposition} {...imageMoveProps(block, question.blocks)} />)}
    </div>
    {active && <div className="my-2 flex flex-wrap items-center gap-2 rounded-lg bg-indigo-50 px-2 py-2 text-xs" aria-label={`${question.number_label || '题目'}属性`}>
      <button type="button" disabled={index === 0} aria-label="题目上移" onClick={() => props.onReorder(question.id, -1)} className="rounded border bg-white px-2 py-1 disabled:opacity-40">↑</button>
      <button type="button" disabled={index === props.siblingCount - 1} aria-label="题目下移" onClick={() => props.onReorder(question.id, 1)} className="rounded border bg-white px-2 py-1 disabled:opacity-40">↓</button>
      <select aria-label="题型" value={question.kind || ''} onChange={event => onPatch(question.id, { kind: (event.target.value || null) as TemplateQuestion['kind'] })} className="max-w-full rounded border bg-white px-1 py-1">
        {kinds.map(kind => <option key={kind.value} value={kind.value}>{kind.label}</option>)}
      </select>
      <label>分值 <input aria-label="题目分值" type="number" min="0" step="0.5" placeholder="待核对" value={question.score_x100 == null ? '' : question.score_x100 / 100}
        onChange={event => onPatch(question.id, { score_x100: event.target.value === '' ? null : Math.round(Number(event.target.value) * 100) })} className="w-16 rounded border px-1 py-1" /></label>
      <select aria-label="移动到大题" value={sectionId} onChange={event => onMove(question.id, event.target.value)} className="max-w-full rounded border bg-white px-1 py-1">
        {document.sections.map(section => <option key={section.id} value={section.id}>移至{section.title}</option>)}
      </select>
      <button type="button" onClick={() => onDelete(question.id)} className="text-rose-700">删除</button>
      <button type="button" onClick={addMaterial} className="text-indigo-700 underline">添加共享材料</button>
      <select aria-label="绑定已有材料" value="" onChange={event => { if (event.target.value) onPatch(question.id, { material_ids: [...new Set([...question.material_ids, event.target.value])] }); }} className="max-w-full rounded border px-1 py-1">
        <option value="">绑定已有材料</option>{materials.filter(item => !question.material_ids.includes(item.id)).map(item => <option key={item.id} value={item.id}>材料 {item.id.slice(0, 6)}</option>)}
      </select>
      {question.material_ids.map(id => <button key={id} type="button" onClick={() => onPatch(question.id, { material_ids: question.material_ids.filter(value => value !== id) })} className="max-w-full truncate rounded bg-white px-2 py-1 text-amber-800">解除材料 {materials.find(item => item.id === id)?.blocks.map(block => block.text || '').join('').slice(0, 18) || id.slice(0, 6)}</button>)}
      {question.children.length > 0 && <button type="button" disabled={!splitAllowed} title={!splitAllowed ? '请先移除题组级选项，并使组分值与所有子题分值之和一致' : undefined} onClick={() => onSplit(question.id)} className="text-indigo-700 underline disabled:cursor-not-allowed disabled:opacity-40">拆分子题</button>}
    </div>}
    {!!question.options.length && <div className="grid gap-1 pl-4 sm:grid-cols-2">{question.options.map(option => <div key={option.id} className="flex flex-wrap gap-1 text-sm"><b>{option.label}</b>{option.blocks.map(block => <TemplateEditorBlock key={block.id} block={block} templateId={document.template_id} assetUrls={props.assetUrls} onChange={patch => onChange(updateBlock(document, block.id, patch))} onSource={onLocate} onComposition={onComposition} {...imageMoveProps(block, option.blocks)} />)}</div>)}</div>}
    {!!question.material_ids.length && <p className="my-1 flex flex-wrap items-center gap-1 text-xs text-amber-800"><span>共享材料：</span>{question.material_ids.map(id => {
      const index = materials.findIndex(item => item.id === id);
      const label = index < 0 ? '材料待核对' : `材料${index + 1}`;
      return <button key={id} type="button" disabled={index < 0 || !props.onLocateMaterial} aria-label={`定位${label}`} onClick={() => props.onLocateMaterial?.(id)} className="rounded bg-amber-50 px-1 underline disabled:no-underline">{label}</button>;
    })}</p>}
    {question.children.map((child, childIndex) => <TemplateQuestionNode key={child.id} {...props} question={child} index={childIndex} siblingCount={question.children.length} />)}
  </article>;
};
