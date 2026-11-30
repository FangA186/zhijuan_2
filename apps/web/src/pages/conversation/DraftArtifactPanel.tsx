import { api } from '../../lib/api';
import type { DraftPaper } from '../../types/draftPaper';
import { hasSeparateAnswerSheet } from '../../types/paperSetup';
import type { useDraftPaper } from './useDraftPaper';

const KIND_LABEL: Record<string, string> = {
  student_docx: '学生试卷 Word', student_pdf: '学生试卷 PDF',
  answer_sheet_docx: '答题卡 Word', answer_sheet_pdf: '答题卡 PDF',
  teacher_answers_docx: '参考答案与评分标准 Word', teacher_answers_pdf: '参考答案与评分标准 PDF',
  teacher_listening_docx: '教师听力稿 Word', teacher_listening_pdf: '教师听力稿 PDF',
};
const STUDENT_KINDS = ['student_docx', 'student_pdf'];
const ANSWER_SHEET_KINDS = ['answer_sheet_docx', 'answer_sheet_pdf'];
const TEACHER_ANSWER_KINDS = ['teacher_answers_docx', 'teacher_answers_pdf'];
const LISTENING_KINDS = ['teacher_listening_docx', 'teacher_listening_pdf'];

export function DraftArtifactPanel({ paper, draft, finalize = false }: {
  paper: DraftPaper; draft: ReturnType<typeof useDraftPaper>; finalize?: boolean;
}) {
  const confirmationId = paper.confirmations.find(item => item.status === 'CONFIRMED')?.confirmation_id || null;
  const kinds = [...STUDENT_KINDS];
  if (hasSeparateAnswerSheet(paper.spec.paper_delivery?.mode)) kinds.push(...ANSWER_SHEET_KINDS);
  if (finalize) kinds.push(...TEACHER_ANSWER_KINDS);
  const allowed = finalize && paper.content?.listening ? [...kinds, ...LISTENING_KINDS] : kinds;
  const kindLabels = Object.fromEntries(allowed.map(kind => [kind, KIND_LABEL[kind]]));
  const partial = paper.content?.status === 'PARTIAL';
  const artifacts = paper.artifacts.filter(item => kindLabels[item.kind] && (finalize ? item.confirmation_id === confirmationId : !item.confirmation_id));
  const latest = artifacts.filter((item,index) => artifacts.findIndex(other => other.kind === item.kind) === index);
  return <div className="space-y-3 text-sm">
    <div className="flex flex-wrap gap-2">
      <button type="button" disabled={draft.readOnly || draft.busy || !paper.content}
        onClick={() => void draft.build(kinds, finalize ? confirmationId : null)}
        className="rounded-lg bg-zinc-900 px-3 py-2 text-white disabled:opacity-40">
        {draft.busy ? '构建中…' : finalize ? '生成定稿文件套件' : '下载初稿 Word/PDF'}
      </button>
      {!finalize && partial && <p className="self-center text-amber-800">当前初稿标记“未完整”，下载文件会保留该标识。</p>}
    </div>
    <ul className="space-y-2">
      {latest.map(item => <li key={item.artifact_id}
        className="flex items-center gap-2 rounded-lg border p-2">
        <span>{kindLabels[item.kind]}</span>
        <span className={`text-xs ${item.status === 'READY' ? 'text-emerald-700' : item.status === 'STALE' ? 'text-amber-700' : 'text-zinc-500'}`}>
          {item.status === 'READY' ? '可下载' : item.status === 'STALE' ? '已过期' : item.status === 'FAILED' ? '失败' : '处理中'}
        </span>
        {item.error && <span className="text-xs text-red-700">{item.error}</span>}
        {item.status === 'READY' && item.download_url && <a href={api.resolveTemplateUrl(item.download_url)} download
          className="ml-auto text-emerald-800 underline">下载</a>}
      </li>)}
    </ul>
    {artifacts.length > latest.length && <details className="text-xs text-zinc-500"><summary>历史构建记录</summary>{artifacts.filter(item => !latest.includes(item)).map(item => <p key={item.artifact_id}>{kindLabels[item.kind]} · {item.status}（旧记录）</p>)}</details>}
  </div>;
}
