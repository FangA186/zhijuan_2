import type { AnnotationRequest } from './previewAnnotations';
import { ScoringProposalSummary } from './ScoringProposalSummary';
import { unwrapScoringPlan } from './scoringGrid';
import { formatScoreX100 } from '../../lib/scoring';
import { useState } from 'react';
import type { DraftPaper, EditProposal } from '../../types/draftPaper';
import type { useDraftPaper } from './useDraftPaper';

export function PaperOperationPanel({ paper, draft, mode: panelMode = 'all', annotations, instructionValue, onInstructionChange, externalBusy = false, onBeforeModify }: {
  paper: DraftPaper; draft: ReturnType<typeof useDraftPaper>; mode?: 'all'|'edit'|'scoring'|'final'; annotations?: AnnotationRequest;
  instructionValue?: string; onInstructionChange?: (value:string)=>void; externalBusy?: boolean;
  onBeforeModify?: (text: string) => Promise<boolean>;
}) {
  const [localInstruction, setLocalInstruction] = useState('');
  const instruction=instructionValue ?? localInstruction;
  const setInstruction=onInstructionChange || setLocalInstruction;
  const [mode, setMode] = useState<'ASK' | 'MODIFY'>(panelMode === 'edit' || panelMode === 'final' ? 'MODIFY' : 'ASK');
  const proposals = paper.operations.filter(item => item.status === 'PROPOSED' && (panelMode === 'all' || (panelMode === 'scoring') === (item.intent === 'SCORING')));
  const answers = paper.operations.filter(item => item.intent === 'ASK' && item.status === 'COMPLETED');
  const running = paper.operations.some(item => ['QUEUED', 'RUNNING', 'RECONCILING'].includes(item.status));
  const annotated = panelMode === 'final' && !!annotations?.count;
  const target = panelMode === 'final' ? annotations?.targetIds || [] : draft.selected;
  const busy = draft.busy || draft.readOnly || externalBusy;
  const send = async (intent: 'ASK' | 'MODIFY' | 'SCORING') => {
    const text = intent === 'SCORING' ? instruction.trim() || '请依据当前试卷和已有要求提出评分方案；没有目标总分时明确说明建议，等待我确认。' : annotated ? annotations!.instruction + (instruction.trim() ? '\n补充要求：' + instruction : '') : instruction;
    if (annotated && annotations?.blocked) return;
    if (intent === 'MODIFY' && onBeforeModify && text.trim()) {
      const handled = await onBeforeModify(text.trim());
      if (handled) return;
    }
    if (text.trim() && await draft.operate(intent, text, panelMode === 'final' ? target : undefined)) {
      setInstruction('');
    }
  };
  return <div className="space-y-4 text-sm">
    <div>
      {panelMode === 'all' && <p className="font-medium">点选元素后提问或修改</p>}
      {panelMode === 'all' && <div className="draft-edit-modes mt-2 flex flex-wrap gap-2">
        <button type="button" onClick={() => setMode('ASK')} aria-pressed={mode === 'ASK'}
          className="draft-mode-tab">提问（不修改）</button>
        <button type="button" onClick={() => setMode('MODIFY')} aria-pressed={mode === 'MODIFY'}
          className="draft-mode-tab">修改（先看差异）</button>
      </div>}
      <label className="draft-instruction-label" htmlFor={`draft-instruction-${panelMode}`}>{panelMode === 'scoring' ? '评分要求（可选）' : mode === 'ASK' ? '想了解什么？' : annotated ? '补充要求（可选）' : '修改要求'}</label>
      <textarea id={`draft-instruction-${panelMode}`} disabled={busy || running} value={instruction} onChange={event => setInstruction(event.target.value)} rows={3}
        placeholder={annotated ? '可补充针对标注位置的修改或排版要求' : panelMode === 'final' ? '改内容或调排版都可直说：如改标题、删题目、主标题居中、缩小间距' : panelMode === 'scoring' ? '例如：总分100分，单选每题2分，其余分值合理分配' : mode === 'ASK' ? '输入你对当前题目的问题' : target.length ? '例如：保留考点，把这道题改得更贴近学生生活' : '输入整卷修改要求；也可以先在左侧选中一道题'}
        className="mt-2 w-full rounded-lg border p-2 text-sm" />
      <div className="mt-2 flex flex-wrap gap-2">
        {panelMode !== 'scoring' && <button type="button" disabled={busy || running || (annotated ? annotations!.blocked : !instruction.trim())}
          onClick={() => send(mode)} className="rounded-lg bg-zinc-900 px-3 py-2 text-white disabled:opacity-40">
          {draft.busy || externalBusy ? '处理中…' : mode === 'ASK' ? '提问' : panelMode === 'edit' ? '生成修改建议' : annotated ? `按 ${annotations!.count} 条批注生成修改方案` : '生成修改方案'}
        </button>}
        {(panelMode === 'scoring' || panelMode === 'all') && <button type="button" disabled={busy || running || !paper.scoring}
          onClick={() => send('SCORING')} className="rounded-lg border border-emerald-700 px-3 py-2 text-emerald-800 disabled:opacity-40">
          {paper.scoring?.revision ? '调整评分方案' : '生成评分方案'}
        </button>}
      </div>
      {panelMode === 'edit' && <p className="draft-ai-footnote">先查看修改前后对比，再决定是否应用。</p>}
      {running && <p role="status" className="mt-2 text-zinc-600">AI处理中，请稍候；结果会以提案形式展示。</p>}
    </div>
    {panelMode !== 'scoring' && answers.length > 0 && <div>
      <p className="font-medium">已读回答</p>
      {answers.map(item => <div key={item.operation_id} className="mt-2 rounded-lg bg-sky-50 p-3">
        <p className="mb-1 text-xs text-zinc-500">基于内容版本 {item.base_content_revision}{item.base_content_revision !== paper.content?.revision ? " · 历史回答" : ""}</p>
        <p className="whitespace-pre-wrap">{item.result?.answer}</p>
        {item.result?.citations?.length ? <p className="mt-1 text-xs text-zinc-500">引用：{item.result.citations.join('、')}</p> : null}
      </div>)}
    </div>}
    {proposals.filter(item => item.intent !== 'SCORING').length > 0 && <div>
      <p className="font-medium">待应用提案</p>
      {proposals.filter(item => item.intent !== 'SCORING').map(item => <ProposalRow key={item.operation_id} item={item} draft={draft} paper={paper} updatePreview={panelMode === 'final'} />)}
    </div>}
    {proposals.filter(item => item.intent === 'SCORING').map(item => <ProposalRow key={item.operation_id} item={item} draft={draft} paper={paper} />)}
  </div>;
}

function ProposalRow({ item, draft, paper, updatePreview }: { updatePreview?: boolean; item: { operation_id: string; intent: 'ASK' | 'MODIFY' | 'SCORING'; proposal?: EditProposal | { plan: unknown } | null }; draft: ReturnType<typeof useDraftPaper>; paper: DraftPaper }) {
  if (item.intent === 'SCORING') {
    const target = unwrapScoringPlan(item.proposal)?.target_total_score_x100;
    return <div className="score-proposal">
      <p className="score-proposal-title">待应用 · 目标总分 {target == null ? '待确定' : `${formatScoreX100(target)}分`}</p>
      <ScoringProposalSummary proposal={item.proposal} content={paper.content} />
      <button type="button" disabled={draft.readOnly || draft.busy} onClick={() => void draft.apply(item.operation_id, 'SCORING')}
        className="rounded-lg bg-emerald-700 px-3 py-2 text-white disabled:opacity-40">应用评分方案</button>
    </div>;
  }
  const proposal = item.proposal as EditProposal | null;
  return <div className="mt-2 rounded-lg border p-3">
    <p className="font-medium">{proposal?.summary || '修改方案'}</p>
    <div className="mt-2 max-h-48 space-y-1 overflow-y-auto text-xs">
      {proposal?.diff?.map((entry, index) => <div key={index} className="rounded bg-zinc-50 p-2">
        <p className="text-zinc-500">{{replace_text:'修改文字',insert_node:'新增内容',delete_node:'删除内容',replace_asset:'替换图片',set_format:'修改格式',set_document_format:'调整整卷排版',set_title:'修改标题',move_node:'移动内容',insert_section:'新增栏目'}[entry.op as 'replace_text'] || '修改内容'} · {entry.node_id === '$document' ? '整卷' : paper.content?.nodes.find(n => n.node_id === entry.node_id)?.number_label || '内容段落'}</p>
        <p className="whitespace-pre-wrap break-words line-through text-red-700">{short(entry.before, entry.op)}</p>
        <p className="whitespace-pre-wrap break-words text-emerald-800">{short(entry.after, entry.op)}</p>
      </div>)}
    </div>
    <button type="button" disabled={draft.readOnly || draft.busy} onClick={() => void draft.apply(item.operation_id, 'MODIFY', updatePreview)}
      className="mt-2 rounded-lg bg-emerald-700 px-3 py-2 text-white disabled:opacity-40">{updatePreview ? '应用修改并更新预览' : '应用修改'}</button>
  </div>;
}

function short(value: unknown, operation?: string) {
  if (value && typeof value === 'object' && ['set_format','set_document_format'].includes(operation || '')) {
    const labels: Record<string,string> = {font_family:'字体',font_size_pt:'字号（磅）',bold:'加粗',italic:'斜体',
      alignment:'对齐',line_spacing:'行距倍数',space_before_pt:'段前间距（磅）',space_after_pt:'段后间距（磅）',
      page_break_before:'段前分页',keep_with_next:'与下段同页',option_layout:'选项排列',question_number_style:'题号样式',
      footer_alignment:'页脚对齐',show_grade:'显示等级栏',grade_label:'等级栏文字',header_text:'页眉文字',footer_text:'页脚文字'};
    const values: Record<string,string> = {left:'左对齐',center:'居中',right:'右对齐',justify:'两端对齐',
      horizontal:'横排',vertical:'竖排',auto:'自动',plain:'数字编号',chinese:'第几题',parenthesized:'括号编号'};
    const displayValue = (item: unknown) => {
      if (typeof item === 'boolean') return item ? '是' : '否';
      return values[String(item)] || String(item);
    };
    return Object.entries(value).map(([key,item]) => (labels[key] || key) + ' ' + displayValue(item)).join('\n');
  }
  if (value == null) return '（无）';
  const text = typeof value === 'string' ? value : JSON.stringify(value);
  return text;
}
