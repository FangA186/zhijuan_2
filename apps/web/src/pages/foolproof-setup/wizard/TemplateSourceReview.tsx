import React, { useEffect, useRef, useState } from 'react';
import { api } from '../../../lib/api';
import type { TemplateAnswerBlock, TemplateDocument, TemplateUnclassifiedAnswer } from '../../../types/templateDocument';
import { TemplateEditorBlock } from './TemplateEditorBlock';

interface Props { document: TemplateDocument; draftVersion: number; assetUrls: Record<string, string>; onChange: (document: TemplateDocument) => void; onLocate: (assetId: string | null, page: number | null) => void }

export const TemplateSourceReview: React.FC<Props> = ({ document, draftVersion, assetUrls, onChange, onLocate }) => {
  const [open, setOpen] = useState(false);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState('');
  const [answers, setAnswers] = useState<TemplateAnswerBlock[]>([]);
  const [unclassified, setUnclassified] = useState<TemplateUnclassifiedAnswer[]>([]);
  const [answerVersion, setAnswerVersion] = useState<number | null>(null);
  const requestId = useRef(0);
  const fetchAnswers = async (version: number) => {
    const current = ++requestId.current;
    setLoading(true); setError('');
    try {
      const result = await api.getTemplateAnswers(document.template_id, version);
      if (current !== requestId.current) return;
      if (result.draft_version !== version) { setError('参考答案版本已变化，请重新载入答案。'); return; }
      setAnswers(result.answers); setUnclassified(result.unclassified); setAnswerVersion(version);
    } catch (cause) {
      if (current === requestId.current) setError(cause instanceof Error ? cause.message : '教师答案读取失败');
    } finally { if (current === requestId.current) setLoading(false); }
  };
  useEffect(() => {
    if (answerVersion === null || answerVersion === draftVersion) return;
    setAnswers([]); setUnclassified([]); setAnswerVersion(null);
    if (open) void fetchAnswers(draftVersion);
  }, [answerVersion, draftVersion, open]);
  const loadAnswers = async () => {
    if (open) { requestId.current += 1; setLoading(false); setOpen(false); return; }
    setOpen(true); if (answerVersion !== draftVersion) await fetchAnswers(draftVersion);
  };
  const handleIssue = (issueId: string, disposition: 'document' | 'answer' | 'excluded') => {
    const issue = document.unresolved.find(item => item.id === issueId);
    if (!issue) return;
    const sourceRows = issue.source_ids.map(sourceId => ({ source_id: sourceId, disposition, node_id: disposition === 'document' ? document.document.id : null,
      reason: disposition === 'excluded' ? '教师确认该原文不进入试卷或参考答案' : null, teacher_acknowledged: disposition === 'excluded' }));
    const blocks = disposition === 'document' ? issue.source_ids.flatMap(id => {
      const source = unclassified.find(item => item.source_id === id);
      return source ? [{ id: crypto.randomUUID(), type: source.asset_id ? 'image' as const : 'text' as const, origin: 'source' as const,
        text: source.text, ...(source.asset_id ? { asset_id: source.asset_id } : {}), source_ids: [id], source_anchor: source.source_anchor }] : [];
    }) : [];
    onChange({ ...document, document: { ...document.document, blocks: [...document.document.blocks, ...blocks], source_ids: [...new Set([...document.document.source_ids, ...issue.source_ids])] },
      source_handling: [...document.source_handling.filter(row => !issue.source_ids.includes(row.source_id)), ...sourceRows],
      unresolved: document.unresolved.filter(item => item.id !== issueId) });
  };
  const sourceAnchor = (sourceId: string) => {
    const blocks = documentBlocks(document);
    return blocks.find(block => block.source_ids?.includes(sourceId))?.source_anchor || unclassified.find(item => item.source_id === sourceId)?.source_anchor;
  };
  const canPromote = (sourceIds: string[]) => sourceIds.every(id => {
    const source = unclassified.find(item => item.source_id === id);
    return !!source && (source.kind !== 'image' || !!source.asset_id);
  });
  const resolveField = (issueId: string) => onChange({ ...document, unresolved: document.unresolved.filter(item => item.id !== issueId) });
  return <section className="border-t border-slate-200 pt-4">
    <button type="button" aria-expanded={open} onClick={() => void loadAnswers()} className="w-full rounded-xl bg-amber-50 px-3 py-2 text-left text-sm font-semibold text-amber-900">{open ? '收起' : '查看教师参考答案（仅教师）'}</button>
    {open && <div className="mt-2 space-y-2 rounded-lg border border-amber-200 bg-white p-3 text-sm">{loading && <p role="status">正在读取教师专用答案…</p>}{error && <p role="alert" className="text-rose-700">{error}</p>}
      {answers.map(item => <div key={item.question_id} className="border-b pb-2"><b>{answerLabel(document, item.question_id)}</b>
        {item.blocks.map(block => <TemplateEditorBlock key={block.id} block={block} templateId={document.template_id} assetUrls={assetUrls}
          disabled onChange={() => {}} onSource={onLocate} onComposition={() => {}} />)}</div>)}
      {unclassified.map(item => <div key={item.source_id} className="rounded bg-amber-50 p-2">
        {item.asset_id && <img src={api.resolveTemplateUrl(assetUrls[item.asset_id] || api.templateAssetUrl(document.template_id, item.asset_id))} alt={item.text || '待核对原件图像'} className="mb-2 max-h-80 max-w-full object-contain" />}
        {item.text && <p>{item.text}</p>}
        {item.kind === 'image' && <p className="mt-1 text-xs font-semibold text-amber-900">注意：原件图像可能包含整页答案，确认后会进入试卷正文。</p>}
        <button type="button" onClick={() => onLocate(item.source_anchor.asset_id, item.source_anchor.page)} className="mt-1 text-xs text-indigo-700 underline">原件第{item.source_anchor.page ?? '?'}页</button>
      </div>)}
      {!loading && !error && !answers.length && !unclassified.length && <p className="text-slate-500">当前版本没有识别到参考答案。</p>}
    </div>}
    <div className="mt-3 space-y-2"><h3 className="text-xs font-bold text-slate-700">原卷覆盖与待核对</h3>
      {document.unresolved.map(issue => <div key={issue.id} className="rounded-lg border border-amber-200 bg-amber-50/70 p-2 text-xs">
        {issue.kind === 'field' && <p className="font-semibold text-slate-800">{fieldIssueLocation(document, issue)}</p>}
        <p>{issue.reason}</p><button type="button" onClick={() => { const source = issue.source_ids.map(sourceAnchor).find(Boolean); if (source) onLocate(source.asset_id, source.page); }} className="mr-3 text-indigo-700 underline">定位原件</button>
        {issue.kind === 'unclassified_source' && <><button type="button" disabled={answerVersion !== draftVersion || !unclassified.length || !canPromote(issue.source_ids)} onClick={() => handleIssue(issue.id, 'document')} className="mr-2 text-indigo-700 underline">作为试卷内容</button><button type="button" disabled={answerVersion !== draftVersion} onClick={() => handleIssue(issue.id, 'answer')} className="mr-2 text-indigo-700 underline">归入教师答案</button><button type="button" onClick={() => handleIssue(issue.id, 'excluded')} className="text-rose-700 underline">排除并确认</button></>}
        {issue.kind !== 'unclassified_source' && <button type="button" onClick={() => resolveField(issue.id)} className="text-indigo-700 underline">已核对，清除此项</button>}
      </div>)}
      {!document.unresolved.length && <p className="text-xs text-emerald-700">没有待核对项</p>}
    </div>
  </section>;
};

function documentBlocks(document: TemplateDocument) {
  const questions = (items: TemplateDocument['sections'][number]['questions']): TemplateDocument['sections'][number]['questions'] => items.flatMap(question => [question, ...questions(question.children)]);
  return [...document.document.blocks, ...document.sections.flatMap(section => [
    ...section.blocks, ...section.materials.flatMap(item => item.blocks), ...questions(section.questions).flatMap(question => [
      ...question.blocks, ...question.options.flatMap(option => option.blocks),
    ]),
  ])];
}

function answerLabel(document: TemplateDocument, questionId: string): string {
  if (questionId.startsWith('reference:')) return '原卷答案附录';
  const find = (items: TemplateDocument['sections'][number]['questions'], parents: string[] = []): string | null => {
    for (const [index, question] of items.entries()) {
      const path = [...parents, question.number_label || `${index + 1}.`];
      if (question.id === questionId) return path.join(' ');
      const nested = find(question.children, path);
      if (nested) return nested;
    }
    return null;
  };
  for (const section of document.sections) {
    const label = find(section.questions);
    if (label) return label;
  }
  return '原卷参考答案';
}

function fieldIssueLocation(document: TemplateDocument, issue: TemplateDocument['unresolved'][number]): string {
  const labels: Record<string, string> = { title: '标题', duration_minutes: '考试时长', total_score_x100: '试卷总分',
    number_label: '题号', question_kind: '题型', score_x100: '分值' };
  const field = labels[issue.field || ''] || '待核对项';
  if (issue.node_id === document.document.id) return `卷面 · ${field}`;
  const sectionIndex = document.sections.findIndex(section => section.id === issue.node_id);
  if (sectionIndex >= 0) return `第${sectionIndex + 1}大题 · ${field}`;
  const findQuestion = (items: TemplateDocument['sections'][number]['questions'], parents: string[] = []): string | null => {
    for (const [index, question] of items.entries()) {
      const path = [...parents, question.number_label || `${index + 1}.`];
      if (question.id === issue.node_id) {
        const top = path[0].endsWith('.') ? path[0].slice(0, -1) : path[0];
        return `第${top}题${path.length > 1 ? ` ${path.slice(1).join(' ')}` : ''} · ${field}`;
      }
      const nested = findQuestion(question.children, path);
      if (nested) return nested;
    }
    return null;
  };
  return document.sections.map(section => findQuestion(section.questions)).find(Boolean) || `原卷结构 · ${field}`;
}
