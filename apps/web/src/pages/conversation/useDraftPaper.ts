import { finalizeReference } from './finalizeReference';
import { createFinalizeAction, type FinalDisposition } from './finalizeAction';
import { createWordLayoutActions } from './wordLayoutActions';
import { useCallback, useEffect, useRef, useState } from 'react';
import { api } from '../../lib/api';
import type { PreviewFormat } from '../../lib/draftPreview';
import { referencePrintPreview, type PrintFile } from '../../lib/referencePrintPreview';
import type { DraftPaper } from '../../types/draftPaper';
import type { WorkbenchSnapshot } from '../../types/conversation';
import { hasSeparateAnswerSheet } from '../../types/paperSetup';
import type { UserRole } from '../../types/workbench';

export function useDraftPaper(snapshot: WorkbenchSnapshot | null, role: UserRole,
  onSessionChange: () => Promise<void>) {
  const enabled = snapshot?.workflow_mode === 'draft_first_v1';
  const processing = enabled && ['QUEUED','RUNNING','RECONCILING'].includes(snapshot?.task?.status || '');
  const [paper, setPaper] = useState<DraftPaper | null>(null);
  const [paperSession, setPaperSession] = useState('');
  const [selected, setSelected] = useState<string[]>([]);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');
  const sequence = useRef(0);
  const finalizeAttempt = useRef<{signature: string; action: (key: string) => Promise<DraftPaper>} | null>(null);
  const pending = useRef<{ signature: string; key: string } | null>(null);
  useEffect(() => {
    const ids = new Set(paper?.content?.nodes.map(node => node.node_id) || []);
    setSelected(current => {
      const valid = current.filter(id => ids.has(id));
      return valid.length === current.length ? current : valid;
    });
  }, [paper?.content]);
  const refresh = useCallback(async () => {
    if (!snapshot || !enabled) return;
    const token = ++sequence.current;
    try {
      const next = await api.getDraftPaper(snapshot.session_id);
      if (token === sequence.current) { setPaper(next); setPaperSession(snapshot.session_id); }
    } catch (err) { if (token === sequence.current) setError(err instanceof Error ? err.message : '初稿读取失败'); }
  }, [snapshot?.session_id, enabled]);
  useEffect(() => {
    if (enabled) void refresh();
    else { setPaper(null); setSelected([]); }
  }, [enabled, snapshot?.session_id, snapshot?.version, snapshot?.task?.version, refresh]);
  useEffect(() => {
    if (!['QUEUED', 'RUNNING'].includes(paper?.layout?.job?.status || '')) return;
    const timer = window.setInterval(() => void refresh(), 1500);
    return () => window.clearInterval(timer);
  }, [paper?.layout?.job?.status, refresh]);
  const run = async (signature: string, action: (key: string) => Promise<DraftPaper>) => {
    if (!snapshot || busy || processing || role !== 'teacher') return false;
    if (pending.current?.signature !== signature) pending.current = { signature, key: crypto.randomUUID() };
    setBusy(true); setError('');
    try {
      const next = await action(pending.current.key);
      setPaper(next); setPaperSession(snapshot.session_id); pending.current = null;
      await onSessionChange();
      return true;
    } catch (err) {
      setError(err instanceof Error ? err.message : '操作失败，请重新读取后核对');
      // Adoption can succeed even if the following confirmation response fails.
      // Refresh only state; never resend either command automatically.
      await onSessionChange().catch(() => {});
      await refresh();
      return false;
    } finally { setBusy(false); }
  };
  const savePaperHeader = (mode:'source'|'custom'|'blank', name:string|null) => snapshot &&
    run('paper-header:'+snapshot.version+':'+mode+':'+(name||''),
      key=>api.savePaperHeader(snapshot.session_id,snapshot.version,mode,name,key));
  const saveSetup = (values:Record<string,unknown>) => snapshot && run('setup:'+snapshot.version+':'+JSON.stringify(values),
    key=>api.saveDraftSetup(snapshot.session_id,snapshot.version,values,key));
  const adviseStyles = (setupId:string,prompt:string,currentStyles?:unknown) => snapshot && run('style-advice:'+snapshot.version+':'+JSON.stringify([setupId,prompt,currentStyles]),
    key=>api.adviseDraftStyles(snapshot.session_id,snapshot.version,setupId,prompt,key,currentStyles));
  const chooseStyles = (setupId:string,adviceId:string|null,styles:unknown,unrestricted=false) => snapshot && run('style-choice:'+snapshot.version+':'+JSON.stringify([setupId,adviceId,styles,unrestricted]),
    key=>api.chooseDraftStyles(snapshot.session_id,snapshot.version,setupId,adviceId,styles,unrestricted,key));
  const startPrepared = (setupId:string) => snapshot && run('start-prepared:'+snapshot.version+':'+setupId,
    key=>api.startPreparedDraft(snapshot.session_id,snapshot.version,setupId,key));
  const enable = () => snapshot && run('enable:' + snapshot.version,
    key => api.enableDraft(snapshot.session_id, snapshot.version, key));
  const generate = (values: Record<string, unknown>) => snapshot && run('generate:' + JSON.stringify(values),
    key => api.generateDraft(snapshot.session_id, snapshot.version, values, key));
  const operate = (intent: 'ASK' | 'MODIFY' | 'SCORING', instruction: string, targets = selected) => {
    const content = paper?.content;
    if (!snapshot || !content || !instruction.trim()) return;
    const signature = 'operation:' + JSON.stringify({ content: content.revision,
      scoring: paper?.scoring?.revision || 0, targets: intent === 'SCORING' ? [] : targets, intent,
      instruction: instruction.trim() });
    // Freeze a single operation_id/idempotency key before dispatch; run() reuses the
    // same pending key so a lost-response retry cannot mint a second operation id.
    if (pending.current?.signature !== signature) pending.current = { signature, key: crypto.randomUUID() };
    const operationId = pending.current.key;
    const request = { operation_id: operationId, base_content_revision: content.revision,
      base_scoring_revision: paper?.scoring?.revision || 0,
      target_node_ids: intent === 'SCORING' ? [] : targets, intent, instruction: instruction.trim() };
    return run(signature, () => api.draftOperation(snapshot.session_id, snapshot.version, request));
  };
  const apply = async (operationId: string, intent: 'MODIFY' | 'SCORING', updatePreview = false) => {
    if (!snapshot) return false;
    const applied = await run('apply:' + operationId,
      key => api.applyDraftProposal(snapshot.session_id, snapshot.version, operationId, intent, key));
    if (applied && updatePreview) {
      try {
        const latest = await api.getWorkbenchSession(snapshot.session_id);
        const current = await api.getDraftPaper(snapshot.session_id);
        const strategy = current.layout?.selected?.strategy;
        if (strategy === 'standard_draft_v1' || strategy === 'reference_pdf_major_v1') {
          await run('preview-after-edit:' + operationId,
            key => api.buildDraftArtifacts(snapshot.session_id, latest.version,
              ['student_docx', 'student_pdf'], null, false, key, strategy === 'reference_pdf_major_v1'));
        } else if (current.layout?.job) {
          const jobId = current.layout.job.job_id;
          await run('preview-after-edit:' + operationId,
            key => api.rebuildDraftLayout(snapshot.session_id, latest.version, jobId, key, true));
        } else {
          setError('修改已应用；请先在版式设置中生成新版预览。');
        }
      } catch (cause) {
        setError('修改已应用，预览更新未完成：' + (cause instanceof Error ? cause.message : '请重新读取状态'));
      }
    }
    return applied;
  };
  const restore = (revision: number) => snapshot && run('restore:' + revision + ':' + snapshot.version,
    key => api.restoreDraft(snapshot.session_id, snapshot.version, revision, key));
  const applyScores = (operationId: string | null, contentRevision: number, scoringRevision: number,
    overrides: Record<string, number>) => snapshot && run('apply-scores:' + JSON.stringify([
    snapshot.session_id, operationId, contentRevision, scoringRevision, overrides,
  ]), key => operationId
    ? api.applyDraftProposal(snapshot.session_id, snapshot.version, operationId, 'SCORING', key, overrides)
    : api.reviseAppliedScores(snapshot.session_id, snapshot.version, contentRevision, scoringRevision, overrides, key));
  const review = () => snapshot && paper?.content && run('review:' + paper.content.revision + ':' + (paper.scoring?.revision || 0),
    key => api.reviewDraft(snapshot.session_id, snapshot.version, paper.content!.revision, paper.scoring?.revision || 0, key));
  const confirm = (notApplicable: boolean, dispositions: { review_id?: string; issue_id?: string; kind?: string; action?: string; reason: string }[]) => {
    if (!snapshot || !paper?.content) return;
    const request = { content_revision: paper.content.revision, base_scoring_revision: paper.scoring?.revision || 0,
      scoring_not_applicable: notApplicable, dispositions };
    return run('confirm:' + JSON.stringify(request), key => api.confirmDraft(snapshot.session_id, snapshot.version, request, key));
  };
  const build = (kinds: string[], confirmationId: string | null) => {
    const delivery = paper?.spec.paper_delivery;
    const requestedKinds = hasSeparateAnswerSheet(delivery?.mode)
      ? kinds : kinds.filter(kind => !kind.startsWith('answer_sheet_'));
    if (!snapshot || !requestedKinds.length) return;
    const needsModel = requestedKinds.some(kind => kind.startsWith('teacher_'))
      || Boolean(delivery?.answer_template && requestedKinds.some(kind => kind.startsWith('answer_sheet_')));
    return run('artifacts:' + requestedKinds.join(',') + ':' + confirmationId,
      key => api.buildDraftArtifacts(snapshot.session_id, snapshot.version, requestedKinds, confirmationId, needsModel, key));
  };
  const buildPreview = async (format: PreviewFormat) => {
    if (!snapshot || paperSession !== snapshot.session_id || !paper?.content) return null;
    if (format === 'docx') return { kind: 'student_docx',
      download_url: api.draftWordPreviewUrl(snapshot.session_id, paper.content.revision),
      content_revision: paper.content.revision };
    let file: PrintFile | null = null;
    const ok = await run('reference-print:' + format + ':' + snapshot.version, async key => {
      const result = await referencePrintPreview(api, snapshot.session_id, format, pdfReference, key);
      file = result.file;
      return result.paper;
    });
    return ok ? file : null;
  };
  const uploadAnswerTemplate = (file:File|null) => snapshot && run('answer-template:'+snapshot.version+':'+(file?.name||'remove')+':'+(file?.lastModified||0),
    key=>api.uploadAnswerTemplate(snapshot.session_id,snapshot.version,file,key));
  const preparePdfLayout = () => snapshot && run('pdf-layout:' + snapshot.version,
    key => api.buildDraftArtifacts(snapshot.session_id, snapshot.version, ['student_docx','student_pdf'], null, false, key, true));
  const rebuildLayout = (jobId: string, unscored?: boolean) => snapshot && run('layout-rebuild:' + jobId + ':' + snapshot.version,
    key => api.rebuildDraftLayout(snapshot.session_id, snapshot.version, jobId, key, false, undefined, unscored));
  const selectStandardLayout = () => snapshot && run('standard-layout:' + snapshot.version,
    key => api.selectStandardLayout(snapshot.session_id, snapshot.version, key));
  const reference = finalizeReference(snapshot ?? null, paperSession === snapshot?.session_id ? paper : null);
  const pdfReference = !!reference && (reference.media_type === 'application/pdf' || reference.media_type.startsWith('image/'));
  const prepareLayout = (unscored = false) => pdfReference ? preparePdfLayout() : snapshot && run('layout:' + snapshot.version,
    key => api.prepareDraftLayout(snapshot.session_id, snapshot.version, key, 'word_pdf', unscored));
  const continueLayoutReview = () => {
    const job = paper?.layout?.job, visual = job?.visual_review;
    if (!snapshot || !job || visual?.status !== 'PAUSED' || !visual.can_continue || !visual.candidate_sha256) return;
    return run('layout-continue:' + job.job_id + ':' + visual.candidate_sha256, async key => {
      const current = await api.getWorkbenchSession(snapshot.session_id);
      return api.continueDraftLayoutReview(snapshot.session_id, current.version, job.job_id,
        visual.content_revision, visual.candidate_sha256!, key);
    });
  };
  const adoptLayout = (jobId: string) => snapshot && run('layout-adopt:' + jobId + ':' + snapshot.version,
    key => api.adoptDraftLayout(snapshot.session_id, snapshot.version, jobId, key));
  const finalizeLayout = (adoptJob: string | null, unscored: boolean, dispositions: FinalDisposition[]) => {
    if (!snapshot || !paper?.content) return;
    const signature = 'finalize-layout:' + JSON.stringify([snapshot.session_id, adoptJob, paper.content.revision,
      paper.scoring?.revision, unscored, dispositions]);
    if (finalizeAttempt.current?.signature !== signature) finalizeAttempt.current = { signature,
      action: createFinalizeAction(api, snapshot.session_id, snapshot.version, paper, adoptJob, unscored, dispositions) };
    return run(signature, finalizeAttempt.current.action);
  };
  const acceptPartial = () => snapshot && paper?.content && run('accept-partial:' + snapshot.version + ':' + paper.content.revision,
    key => api.acceptPartialDraft(snapshot.session_id, snapshot.version, paper.content!.revision, key));
  const { editWordLayout, resetWordLayout, recognizeWordTemplateSlots } = createWordLayoutActions(snapshot, paper, run);
  return { continueLayoutReview, previewTask: snapshot?.task, buildPreview, saveSetup, savePaperHeader,adviseStyles,chooseStyles,startPrepared,uploadAnswerTemplate, finalizeLayout, pdfReference, preparePdfLayout, reference, rebuildLayout, selectStandardLayout, prepareLayout, adoptLayout, readOnly: role !== 'teacher', enabled, paper: paperSession === snapshot?.session_id ? paper : null, selected, setSelected, busy: busy || processing, error, refresh, enable, generate, operate, apply,
    restore, review, confirm, build, applyScores, acceptPartial, editWordLayout, resetWordLayout, recognizeWordTemplateSlots };
}
