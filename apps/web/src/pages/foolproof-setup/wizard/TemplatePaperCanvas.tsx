import React from 'react';
import type { TemplateDocument, TemplateQuestion } from '../../../types/templateDocument';
import { addQuestion, addSection, deleteSection, deleteQuestion, moveQuestion, moveQuestionOrder, moveSection, splitQuestion, updateBlock, updateQuestion, updateSection } from '../../../lib/templateDocumentOperations';
import { questionImageTargets } from '../../../lib/templateDocumentImageOperations';
import { TemplateEditorBlock } from './TemplateEditorBlock';
import { TemplateQuestionNode } from './TemplateQuestionNode';

interface Props {
  document: TemplateDocument; assetUrls?: Record<string, string>; selected: Set<string>; onSelected: (ids: Set<string>) => void;
  onChange: (document: TemplateDocument) => void; onLocate: (assetId: string | null, page: number | null) => void; onComposition: (active: boolean) => void;
}

export const TemplatePaperCanvas: React.FC<Props> = ({ document, assetUrls, selected, onSelected, onChange, onLocate, onComposition }) => {
  const questionTargets = questionImageTargets(document);
  const patchQuestion = (id: string, patch: Partial<TemplateQuestion>) => onChange(updateQuestion(document, id, patch));
  const toggleSelected = (id: string) => { const next = new Set(selected); next.has(id) ? next.delete(id) : next.add(id); onSelected(next); };
  return <main className="min-h-[50vh] min-w-0 flex-1 bg-slate-100 px-2 py-5 sm:px-5">
    <article className="mx-auto min-h-[1056px] w-full max-w-[794px] bg-white px-5 py-8 shadow-xl ring-1 ring-slate-200 sm:px-14 sm:py-14">
      <input aria-label="试卷标题" value={document.document.title} onCompositionStart={() => onComposition(true)} onCompositionEnd={() => onComposition(false)} onChange={event => onChange({ ...document, document: { ...document.document, title: event.target.value } })} className="w-full border-b border-transparent text-center text-2xl font-bold text-slate-900 outline-none hover:border-indigo-200 focus:border-indigo-500 sm:text-3xl" />
      <div className="mt-4 flex flex-wrap justify-center gap-3 text-sm text-slate-600">
        <label>考试时间 <input type="number" min="1" max="600" aria-label="考试时间（分钟）" placeholder="待核对" value={document.document.duration_minutes ?? ''} onChange={event => onChange({ ...document, document: { ...document.document, duration_minutes: event.target.value ? Number(event.target.value) : null } })} className="w-20 border-b border-slate-300 bg-transparent text-center outline-indigo-400" /> 分钟</label>
        <label>满分 <input type="number" min="0" step="0.5" aria-label="试卷总分" placeholder="待核对" value={document.document.total_score_x100 == null ? '' : document.document.total_score_x100 / 100} onChange={event => onChange({ ...document, document: { ...document.document, total_score_x100: event.target.value ? Math.round(Number(event.target.value) * 100) : null } })} className="w-20 border-b border-slate-300 bg-transparent text-center outline-indigo-400" /> 分</label>
      </div>
      <div className="mt-5">{document.document.blocks.map(block => <TemplateEditorBlock key={block.id} block={block} templateId={document.template_id} assetUrls={assetUrls} onChange={patch => onChange(updateBlock(document, block.id, patch))} onSource={onLocate} onComposition={onComposition} />)}</div>
      {document.sections.map((section, sectionIndex) => <section key={section.id} id={`template-section-${section.id}`} className="mt-8 scroll-mt-24">
        <div className="flex flex-col items-stretch gap-2 border-b border-slate-200 pb-2 sm:flex-row sm:flex-wrap sm:items-center">
          <input aria-label={`第${sectionIndex + 1}大题标题`} value={section.title} onCompositionStart={() => onComposition(true)} onCompositionEnd={() => onComposition(false)} onChange={event => onChange(updateSection(document, section.id, { title: event.target.value }))} className="w-full min-w-0 flex-1 bg-transparent text-lg font-bold text-slate-900 outline-indigo-400 sm:w-auto" />
          <div className="flex w-full flex-wrap items-center gap-2 sm:w-auto">
            <label className="text-xs text-slate-600">本题组分值 <input aria-label={`第${sectionIndex + 1}大题分值`} type="number" step="0.5" placeholder="待核对" value={section.score_x100 == null ? '' : section.score_x100 / 100} onChange={event => onChange(updateSection(document, section.id, { score_x100: event.target.value ? Math.round(Number(event.target.value) * 100) : null }))} className="w-16 rounded border px-1 py-1" /></label>
            <button type="button" aria-label="大题上移" disabled={sectionIndex === 0} onClick={() => onChange(moveSection(document, section.id, -1))} className="rounded border px-2 py-1 text-xs disabled:opacity-40">↑</button>
            <button type="button" aria-label="大题下移" disabled={sectionIndex === document.sections.length - 1} onClick={() => onChange(moveSection(document, section.id, 1))} className="rounded border px-2 py-1 text-xs disabled:opacity-40">↓</button>
            <button type="button" aria-label="删除大题" onClick={() => onChange(deleteSection(document, section.id))} className="rounded border px-2 py-1 text-xs text-rose-700">删大题</button>
            <button type="button" onClick={() => onChange(addQuestion(document, section.id))} className="text-xs text-indigo-700">+ 加小题</button>
          </div>
        </div>
        {section.blocks.map(block => <TemplateEditorBlock key={block.id} block={block} templateId={document.template_id} assetUrls={assetUrls} onChange={patch => onChange(updateBlock(document, block.id, patch))} onSource={onLocate} onComposition={onComposition} />)}
        {!!section.materials.length && <div className="my-3 space-y-3 rounded-xl bg-amber-50/60 p-3">{section.materials.map(material => <div key={material.id} id={`template-material-${material.id}`} className="scroll-mt-24 border-l-2 border-amber-300 pl-2"><p className="text-[11px] font-semibold text-amber-800">共享材料</p>{material.blocks.map(block => <TemplateEditorBlock key={block.id} block={block} templateId={document.template_id} assetUrls={assetUrls} onChange={patch => onChange(updateBlock(document, block.id, patch))} onSource={onLocate} onComposition={onComposition} />)}
        </div>)}</div>}
        {section.questions.map((question, index) => <TemplateQuestionNode key={question.id} question={question} index={index} siblingCount={section.questions.length} sectionId={section.id} sectionTitle={section.title} document={document} selected={selected} questionTargets={questionTargets}
          onSelect={toggleSelected} onChange={onChange} onPatch={patchQuestion} onMove={(id, target) => onChange(moveQuestion(document, id, target))} onDelete={id => onChange(deleteQuestion(document, id))}
          onLocate={onLocate} onComposition={onComposition} onSplit={id => onChange(splitQuestion(document, id))} onReorder={(id, offset) => onChange(moveQuestionOrder(document, id, offset))} assetUrls={assetUrls}
          onLocateMaterial={id => globalThis.document.getElementById(`template-material-${id}`)?.scrollIntoView({ behavior: 'smooth', block: 'center' })} />)}
      </section>)}
      <button type="button" onClick={() => onChange(addSection(document))} className="mt-8 w-full rounded-lg border border-dashed border-indigo-300 py-3 text-sm font-semibold text-indigo-700">+ 添加大题</button>
    </article>
  </main>;
};
