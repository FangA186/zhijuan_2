import React, { useEffect, useRef } from 'react';
import { canMergeQuestions, mergeQuestions, questionTotals, scoreAudit } from '../../../lib/templateDocumentOperations';
import type { TemplateDocument } from '../../../types/templateDocument';
import type { TemplateRecord } from '../../../types/regionalTemplate';
import type { TemplateAssetDetail } from '../../../types/templateDocument';
import { TemplateEditorOutline } from './TemplateEditorOutline';
import { TemplatePaperCanvas } from './TemplatePaperCanvas';
import { TemplateOriginalPanel } from './TemplateOriginalPanel';
import { TemplateSourceReview } from './TemplateSourceReview';

interface Props {
  document: TemplateDocument; draftVersion: number; record: TemplateRecord | null; assetUrls: Record<string, string>; assetDetails: Record<string, TemplateAssetDetail>; selected: Set<string>; onSelected: (ids: Set<string>) => void;
  onChange: (document: TemplateDocument) => void; onLocate: (assetId: string | null, page: number | null) => void; onComposition: (active: boolean) => void;
  showOutline: boolean; showOriginal: boolean; sourceAck: boolean; regionAck: boolean; onSourceAck: (value: boolean) => void; onRegionAck: (value: boolean) => void; onPreviewReady: (value: boolean) => void;
  anchor?: { asset_id: string | null; page: number | null } | null;
}

export const TemplateEditorBody: React.FC<Props> = props => {
  const { document, draftVersion, record, selected, onSelected, onChange, onLocate, onComposition } = props;
  const originalPanelRef = useRef<HTMLElement | null>(null);
  useEffect(() => {
    if (!props.showOriginal || !props.anchor?.asset_id || typeof window === 'undefined') return;
    if (!window.matchMedia('(min-width: 1024px)').matches) {
      originalPanelRef.current?.scrollIntoView({ behavior: 'smooth', block: 'start' });
    }
  }, [props.showOriginal, props.anchor]);
  const selectedSections = document.sections.filter(section => section.questions.some(question => selected.has(question.id))).map(section => section.id);
  const oneSection = selectedSections.length === 1;
  const mergeAllowed = oneSection && canMergeQuestions(document, selectedSections[0], [...selected]);
  const totals = questionTotals(document);
  const scores = scoreAudit(document);
  const expected = document.document.total_score_x100;
  const sum = document.sections.reduce((total, section) => total + (section.score_x100 ?? 0), 0);
  const goto = (id: string) => window.document.getElementById(`template-section-${id}`)?.scrollIntoView({ behavior: 'smooth', block: 'start' });
  return <div className={`grid min-h-full grid-cols-1 ${props.showOriginal ? 'lg:grid-cols-[190px_minmax(0,1fr)_270px]' : 'lg:grid-cols-[190px_minmax(0,1fr)]'}`}>
    <aside className={`${props.showOutline ? 'block' : 'hidden'} border-r border-slate-200 bg-white p-3 lg:block`}><TemplateEditorOutline document={document} onNavigate={goto} /></aside>
    <div className="flex min-w-0 flex-col">
      {selected.size > 0 && <div className="flex flex-wrap items-center gap-2 border-b bg-indigo-50 px-3 py-2 text-xs">
        <span>已选 {selected.size} 题</span><button type="button" disabled={!mergeAllowed} title={!mergeAllowed ? '请选择同一大题中连续的小题' : undefined} onClick={() => { onChange(mergeQuestions(document, selectedSections[0], [...selected])); onSelected(new Set()); }} className="rounded border bg-white px-2 py-1 disabled:opacity-40">合并为题组</button>
        <button type="button" onClick={() => onSelected(new Set())} className="ml-auto text-indigo-700">清除选择</button>
      </div>}
      <TemplatePaperCanvas document={document} assetUrls={props.assetUrls} selected={selected} onSelected={onSelected} onChange={onChange} onLocate={onLocate} onComposition={onComposition} />
      <div className="sticky bottom-0 border-t border-slate-200 bg-white/95 p-2 text-center text-xs text-slate-600 backdrop-blur">
        {totals.count} 题 · 小题分值合计 {recordScore(totals.score_x100)} 分 · {totals.unknownScores ? `${totals.unknownScores} 题分值待核` : '小题分值已填'} · 大题合计 {recordScore(sum)}{document.sections.some(section => section.score_x100 == null) ? '（含待核）' : ''} / 卷面总分 {expected == null ? '待核对' : recordScore(expected)} · {scores.matches ? '分值一致' : '分值未核平，暂不能确认'}
      </div>
      <div className="bg-white px-3 pb-4"><TemplateSourceReview document={document} draftVersion={draftVersion} assetUrls={props.assetUrls} onChange={onChange} onLocate={onLocate} /></div>
    </div>
    <aside ref={originalPanelRef} className={`${props.showOriginal ? 'block' : 'hidden'} self-start border-l border-slate-200 bg-white p-3 lg:sticky lg:top-2 lg:max-h-[calc(100dvh-5rem)] lg:overflow-y-auto lg:overscroll-contain`}>
      <TemplateOriginalPanel templateId={document.template_id} record={record} assetUrls={props.assetUrls} assetDetails={props.assetDetails} anchor={props.anchor} regionDifference={Boolean(record?.source_region && (record.source_region.province_code !== record.target_region.province_code || record.source_region.city_code !== record.target_region.city_code))} onSourceAck={props.onSourceAck} onRegionAck={props.onRegionAck} onPreviewReady={props.onPreviewReady} sourceAck={props.sourceAck} regionAck={props.regionAck} />
    </aside>
  </div>;
};

const recordScore = (value: number) => (value / 100).toFixed(2).replace(/\.00$/, '');
