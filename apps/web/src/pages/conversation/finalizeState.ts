import type { DraftPaper } from '../../types/draftPaper';
import { hasSeparateAnswerSheet } from '../../types/paperSetup';

export const FINAL_FILE_GROUPS = [
  { name: '学生试卷', prefix: 'student' },
  { name: '答题卡', prefix: 'answer_sheet' },
  { name: '参考答案与评分标准', prefix: 'teacher_answers' },
];
export const FINAL_KINDS = FINAL_FILE_GROUPS.flatMap(g => [g.prefix + '_docx', g.prefix + '_pdf']);
export type FinalLayoutMode = 'reference' | 'pdf' | 'standard';
export function savedLayoutMode(paper: DraftPaper, pdfSource = false): FinalLayoutMode {
  const prefs = paper.spec.layout_preferences as { source?: string } | undefined;
  return prefs?.source === 'standard_draft_v1' ? 'standard' : prefs?.source === 'reference_pdf_major_v1' || pdfSource ? 'pdf' : 'reference';
}
export function finalizeState(paper: DraftPaper, mode = savedLayoutMode(paper), unscored = false) {
  const delivery = paper.spec.paper_delivery?.mode;
  const combined = delivery === 'combined';
  const separateAnswerSheet = hasSeparateAnswerSheet(delivery);
  const baseGroups = FINAL_FILE_GROUPS
    .filter(group => separateAnswerSheet || group.prefix !== 'answer_sheet')
    .map(group => combined && group.prefix === 'student' ? {...group, name: '题卡合一试卷'} : group);
  const content = paper.content, scoring = paper.scoring, job = paper.layout?.job, selected = paper.layout?.selected;
  const fileGroups = content?.listening ? [...baseGroups,{name:'教师听力稿',prefix:'teacher_listening'}] : baseGroups;
  const finalKinds=fileGroups.flatMap(g=>[g.prefix+'_docx',g.prefix+'_pdf']);
  const matches = !!content && job?.content_revision === content.revision;
  const sameScoreMode = !scoring?.items.length || (job?.scoring_not_applicable ?? false) === unscored;
  const currentInputs = matches && sameScoreMode && job?.input_current !== false && job?.renderer_current === true;
  const previewsList = job?.previews || [];
  const wordReady = Boolean(job?.word_ready ?? previewsList.some(p => p.format === 'docx'));
  const pdfReady = Boolean(job?.pdf_ready ?? previewsList.some(p => p.format === 'pdf'));
  const currentPreview = currentInputs && !!previewsList.length;
  const referenceReady = currentPreview && job?.quality?.status === 'PASS' && job.teacher_confirmable === true;
  const standardPreview = paper.artifacts.find(a => !a.confirmation_id && a.kind === 'student_docx'
    && a.status === 'READY' && a.content_revision === content?.revision && (a.scoring_revision || 0) === (scoring?.revision || 0));
  const pdfMode = mode === 'pdf';
  const pdfSelected = selected?.strategy === 'reference_pdf_major_v1';
  const pdfPreview = pdfSelected && paper.artifacts.find(a => !a.confirmation_id && a.kind === 'student_pdf'
    && a.status === 'READY' && a.content_revision === content?.revision && (a.scoring_revision || 0) === (scoring?.revision || 0));
  const layoutApplied = !!selected && !selected.stale
    && (pdfMode ? pdfSelected : mode === 'standard' ? selected.strategy === 'standard_draft_v1'
      : referenceReady && selected.content_revision === content?.revision && selected.source_job_id === job?.job_id);
  const confirmation = layoutApplied ? paper.confirmations.find(c => c.status === 'CONFIRMED'
    && c.content_revision === content?.revision && c.scoring_revision === scoring?.revision
    && c.scoring_not_applicable === unscored) : undefined;
  const prepared = mode === 'reference' ? referenceReady : layoutApplied && (!!standardPreview && (!pdfMode || !!pdfPreview)
    || !!confirmation);
  const artifacts = confirmation ? finalKinds.map(kind => paper.artifacts.find(a => a.kind === kind
    && a.confirmation_id === confirmation.confirmation_id && a.content_revision === content?.revision
    && a.scoring_revision === scoring?.revision)).filter(a => a !== undefined) : [];
  const allReady = finalKinds.every(kind => artifacts.some(a => a.kind === kind && a.status === 'READY' && a.download_url));
  const building = artifacts.some(a => ['QUEUED', 'BUILDING'].includes(a.status));
  const layoutRunning = mode === 'reference' && !!job && ['QUEUED', 'RUNNING', 'RECONCILING'].includes(job.status);
  const scoreReady = !!scoring && scoring.content_revision === content?.revision
    && !['STALE', 'UNSPECIFIED', 'NOT_APPLICABLE'].includes(scoring.status)
    && scoring.calculation?.maximum_x100 != null && !scoring.calculation.unknown_item_ids.length;
  const review = paper.reviews.find(r => r.content_revision === content?.revision && r.scoring_revision === scoring?.revision);
  const issues = (review?.report.issues || []).filter(i => i.severity !== 'INFO');
  let layoutReason = '';
  if (mode === 'reference') {
    if (job?.status === 'RECONCILING') layoutReason = '原任务结果待核对，请重新读取状态；不要重复发起。';
    else if (layoutRunning) layoutReason = '正在准备版式预览，完成后会自动更新。';
    else if (job && !matches) layoutReason = '题目已更新，旧预览已过期，请重新生成。';
    else if (job && (!sameScoreMode || job.input_current === false || job.renderer_current === false)) layoutReason = '请刷新当前版本的预览。';
    else if (currentInputs && wordReady && !pdfReady && (job?.pdf_ready === false || !job?.quality?.issues?.length)) layoutReason = 'Word 预览已生成，PDF 转换未完成；可先查看或下载 Word，或刷新重试 PDF。';
    else if (currentPreview && !referenceReady) layoutReason = job?.quality?.issues.join('；') || '版式检查尚未通过，请核对后刷新预览。';
    else if (job?.visual_review?.status === 'PAUSED') layoutReason = '版式预览已生成，等待确认是否继续 AI 复核。';
    else if (job?.error) layoutReason = job.error;
    else if (job && job.renderer_current !== true) layoutReason = '版式预览需要更新，请刷新后核对。';
  }
  if (pdfMode && pdfSelected && !prepared) {
    layoutReason = paper.artifacts.find(a => !a.confirmation_id && a.status === 'FAILED' && ['student_docx','student_pdf'].includes(a.kind))?.error || '';
  }
  const confirmReason = !prepared ? '正在等待版式准备完成。' : content?.status !== 'EDITABLE_DRAFT'
    ? '当前试卷内容尚不完整，请返回初稿检查。' : !unscored && !scoreReady ? '请先在编辑页「调整分值」中设置完整分值，或切换为无分值练习卷。' : '';
  const step = !prepared ? 1 : !confirmation ? 2 : 3;
  return { finalKinds,fileGroups,combined,separateAnswerSheet,job, selected, matches, currentInputs, currentPreview, wordReady, pdfReady, prepared, layoutApplied, confirmation, artifacts, allReady,
    building, layoutRunning, scoreReady, issues, review, layoutReason, confirmReason, step, standardPreview, pdfPreview };
}
