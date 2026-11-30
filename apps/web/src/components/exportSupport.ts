import { selectionLabels } from '../lib/answerScoring.ts';
import type { GeneratedCandidate } from '../types/candidate';
import type { ExamSpec } from '../types/spec';
import { formatScoreX100 } from '../lib/scoring.ts';
import { hasSectionBindings, paperSectionGroups } from '../pages/exam-paper/paperSections.ts';

export const getSafeAnswerText = (ans: any, cand: any): string => {
  if (!ans && !cand) return '见解析';
  const labels = selectionLabels(cand?.public, ans);
  if (labels.length) return labels.join('、');
  if (typeof ans?.answer_text === 'string' && ans.answer_text.trim()) return ans.answer_text;
  if (Array.isArray(ans?.accepted_answers) && ans.accepted_answers.length > 0) {
    const first = ans.accepted_answers[0];
    if (typeof first === 'string' && first.trim()) return first;
    if (first && typeof first.value === 'string' && first.value.trim()) return first.value;
  }
  const solution = Array.isArray(ans?.solution) ? ans.solution : ans?.explanation;
  if (Array.isArray(solution)) {
    const text = solution.map(block => block?.type === 'math' ? `$${block.latex}$`
      : block?.type === 'text' ? block.text : block?.alt || '').join('');
    if (text.trim()) return text;
  }
  if (typeof cand?.answer === 'string' && cand.answer.trim()) return cand.answer;
  if (cand?.answer && typeof cand.answer.value === 'string') return cand.answer.value;
  return '见解析';
};

export const answerForQuestion = (candidate: GeneratedCandidate, localId: string): any => {
  const answers = candidate.private?.answers as unknown as Array<{
    local_question_id?: string; target_local_id?: string;
  }>;
  return answers?.find(answer => answer.local_question_id === localId)
    || answers?.find(answer => answer.target_local_id === localId);
};

export const validationCheckId = (localId: string, groupRootId?: string): string => groupRootId || localId;

export const escapeHtml = (value: unknown): string => String(value ?? '').replace(/[&<>"']/g, (char) => ({
  '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;',
})[char]!);

const questionHasAssets = (question: GeneratedCandidate['public']): boolean =>
  !!question.prompt?.some((block) => block.type === 'asset')
  || !!question.options?.some((option) => option.content?.some((block) => block.type === 'asset'))
  || !!question.children?.some(questionHasAssets);

export const candidateHasAssets = (candidate: GeneratedCandidate): boolean =>
  questionHasAssets(candidate.public)
  || !!candidate.private?.answers?.some((answer) =>
    [answer.explanation, (answer as any).solution].some(blocks => blocks?.some((block: { type: string }) => block.type === 'asset')));

export const downloadJson = (data: unknown, title: string, label: string) => {
  const blob = new Blob([JSON.stringify(data, null, 2)], { type: 'application/json' });
  const url = URL.createObjectURL(blob);
  const a = document.createElement('a');
  a.href = url;
  a.download = `${title}_${label}.json`;
  a.click();
  URL.revokeObjectURL(url);
};

export const downloadDocx = (spec: ExamSpec, candidates: GeneratedCandidate[], fontSizePt: number) => {
  const shownMaterials = new Set<string>();
  const materials = new Map((spec.provided_materials || []).map(material => [material.id, material]));
  const text = (blocks: any[]) => blocks.map(block => block.type === 'math' ? `$${block.latex}$` : block.text || '').join('');
  const renderQuestion = (question: any, candidate: GeneratedCandidate, fallbackOrder: number): string => {
    if (question.kind === 'material_group') {
      shownMaterials.add(question.material_group_id || question.local_id);
      return `<div style="border:1pt solid #bae6fd;padding:8pt;margin:6pt 0;"><b>共享阅读材料</b><div>${escapeHtml(text(question.prompt))}</div>${question.children.map((child: any, index: number) => renderQuestion(child, candidate, index + 1)).join('')}</div>`;
    }
    const number = question.order || fallbackOrder;
    const shared = question.material_ids.map((id: string) => materials.get(id)).filter((material: any) => material && !shownMaterials.has(material.id));
    shared.forEach((material: any) => shownMaterials.add(material.id));
    const answer = answerForQuestion(candidate, question.local_id);
    const answerText = getSafeAnswerText(answer, { public: question });
    const options = question.options.map((option: any, index: number) => `<div><b>${escapeHtml(option.label || String.fromCharCode(65 + index))}.</b> ${escapeHtml(text(option.content || []))}</div>`).join('');
    const children = question.children.map((child: any, index: number) => renderQuestion(child, candidate, index + 1)).join('');
    return `${shared.map((item: any) => `<div><b>${escapeHtml(item.title)}</b><div>${escapeHtml(item.text)}</div></div>`).join('')}<div style="margin-bottom:14pt;"><div><b>${number}.</b> ${escapeHtml(text(question.prompt))} (${formatScoreX100(question.score_x100)}分)</div>${options}<div><b>【参考答案】:</b> ${escapeHtml(answerText)}</div>${answer?.explanation?.length ? `<div><b>【详细解析】:</b> ${escapeHtml(text(answer.explanation))}</div>` : ''}${children}</div>`;
  };
  const structured = hasSectionBindings(candidates);
  const questionsHtml = structured
    ? paperSectionGroups(spec.sections, candidates).map((group, index) => `<h2>第 ${index + 1} 大题 · ${escapeHtml(group.title)}（${group.question_count}小题，共 ${group.score_x100 / 100} 分）</h2>${group.candidates.map((candidate, order) => renderQuestion(candidate.public, candidate, order + 1)).join('')}`).join('')
    : candidates.map((candidate, index) => renderQuestion(candidate.public, candidate, index + 1)).join('');
  const html = `<html xmlns:o='urn:schemas-microsoft-com:office:office' xmlns:w='urn:schemas-microsoft-com:office:word' xmlns='http://www.w3.org/TR/REC-html40'><head><meta charset='utf-8'><title>${escapeHtml(spec.title)}</title><style>body { font-family: 'SimSun', serif; font-size: ${fontSizePt}pt; line-height: 1.6; } h1 { text-align: center; font-size: 16pt; font-weight: bold; margin-bottom: 6pt; } .meta { text-align: center; font-size: 10pt; color: #555; margin-bottom: 20pt; }</style></head><body><h1>${escapeHtml(spec.title)}</h1><div class="meta">考试时长: ${spec.duration_minutes || 90} 分钟 | 满分: ${formatScoreX100(spec.total_score_x100)} 分</div>${questionsHtml}</body></html>`;
  const blob = new Blob(['\ufeff' + html], { type: 'application/msword' });
  const url = URL.createObjectURL(blob);
  const a = document.createElement('a');
  a.href = url;
  a.download = `${spec.title}.doc`;
  a.click();
  URL.revokeObjectURL(url);
};
