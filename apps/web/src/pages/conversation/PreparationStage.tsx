import { useEffect, useRef, useState } from 'react';
import { api } from '../../lib/api';
import type { useConversation } from './useConversation';
import { DraftRequirementSources } from './DraftRequirementSources';
import { ConversationComposer } from './ConversationComposer';
import { AddMultiPaperModal } from './AddMultiPaperModal';
import { MultiPaperCardsView } from './MultiPaperCardsView';
import { usePaperListContext } from './PaperListContext';
import { PreparationIssue } from './PreparationIssue';
import { StepOneModeBar, type StepOneTabMode } from './StepOneModeBar';
import { preparationState } from './preparationState';

export function PreparationStage({ state, onNext, onSubmitted, onDetails }: {
  state: ReturnType<typeof useConversation>; onNext: () => void; onSubmitted: () => void; onDetails: () => void;
}) {
  const snapshot = state.snapshot!, bookButton = useRef<HTMLButtonElement>(null);
  const paperList = usePaperListContext();
  const [footer, setFooter] = useState<HTMLDivElement | null>(null);
  const last = [...snapshot.messages].reverse().find(m => m.role === 'user');
  const preparation = preparationState(snapshot, paperList?.totalPapers || 0);
  const [starting, setStarting] = useState(false);
  const [stageMode, setStageMode] = useState<StepOneTabMode>(() => (paperList?.groups?.length ? 'multi' : 'single'));
  const [addModalOpen, setAddModalOpen] = useState(false);
  const startKey = useRef('');
  const autoSwitchedRef = useRef('');

  useEffect(() => {
    const key = `${snapshot.session_id}:${paperList?.groups?.length || 0}`;
    if (paperList?.groups?.length && autoSwitchedRef.current !== snapshot.session_id) {
      autoSwitchedRef.current = snapshot.session_id;
      setStageMode('multi');
    } else if (!paperList?.groups?.length && autoSwitchedRef.current === key) {
      autoSwitchedRef.current = '';
    }
  }, [snapshot.session_id, paperList?.groups?.length]);

  const hasChangedDraft = Boolean(state.files.length) || (Boolean(state.text.trim()) && state.text.trim() !== (last?.text || '').trim());
  const readySet = new Set(['COMPLETED', 'PARTIAL', 'MANUAL_OVERRIDE']);

  const proceedMulti = async () => {
    const cur = await api.getWorkbenchSession(snapshot.session_id);
    const mu = cur.material_understanding;
    if (mu && readySet.has(mu.status) && !mu.stale) { await state.load(cur.session_id); onNext(); return; }
    const hasUploaded = cur.files.some(f => f.kind === 'original');
    if (hasUploaded) {
      startKey.current ||= crypto.randomUUID();
      if (await state.understandPreparation(cur.version)) onSubmitted();
    } else {
      startKey.current = 'manual-' + cur.version;
      if (await state.manualContinuePreparation(cur.version, [])) { startKey.current = ''; onNext(); }
    }
  };

  const runNext = async () => {
    if (starting || state.busy || state.sending) return;
    setStarting(true);
    try {
      if (stageMode === 'multi' && paperList && paperList.totalPapers > 0) {
        if (hasChangedDraft) await state.send();
        await proceedMulti();
        return;
      }
      if (hasChangedDraft) { const saved = await state.send(); if (!saved) return; }
      else if (state.text.trim()) state.setText('');
      const current = await api.getWorkbenchSession(snapshot.session_id);
      if (current.material_understanding && readySet.has(current.material_understanding.status) && !current.material_understanding.stale) {
        await state.load(snapshot.session_id); onNext(); return;
      }
      startKey.current ||= crypto.randomUUID();
      if (await state.understandPreparation(current.version)) onSubmitted();
    } finally { setStarting(false); }
  };

  const runManualContinue = async (ignoredIds: string[] = []) => {
    if (starting || state.busy || state.sending) return;
    setStarting(true);
    try {
      if (hasChangedDraft) { const saved = await state.send(); if (!saved) return; }
      else if (state.text.trim()) state.setText('');
      const current = await api.getWorkbenchSession(snapshot.session_id);
      startKey.current = 'manual-' + current.version;
      if (!(await state.manualContinuePreparation(current.version, ignoredIds))) startKey.current = '';
    } finally { setStarting(false); }
  };

  useEffect(() => {
    if (snapshot.material_understanding && readySet.has(snapshot.material_understanding.status) && !snapshot.material_understanding.stale && startKey.current) {
      startKey.current = ''; onNext();
    }
  }, [snapshot.material_understanding?.status, snapshot.material_understanding?.stale, snapshot.version]);

  const busy = preparation.pending || state.sending || Boolean(paperList?.busy);
  const isMulti = stageMode === 'multi' && Boolean(paperList);
  const canProceed = isMulti
    ? Boolean(paperList && paperList.totalPapers > 0)
    : preparation.canSubmit;
  const canManualFooter = !isMulti && !preparation.pending && !preparation.ready && state.role === 'teacher'
    && (preparation.canManualContinue || Boolean(state.text.trim() || state.files.length));

  const openAdd = () => { paperList?.cancelEdit(); setAddModalOpen(true); };
  const closeModal = () => { setAddModalOpen(false); paperList?.cancelEdit(); };

  return <div className="six-stage six-preparation">
    <header className="six-heading"><h2>准备材料</h2></header>
    {paperList && <StepOneModeBar mode={stageMode} totalPapers={paperList.totalPapers} maxPapers={paperList.maxPapers}
      disabled={busy} onModeChange={next => setStageMode(next)} />}
    {isMulti && paperList?.undoGroup && <div className="pl-undo-bar" role="status">
      <span>已移除「{paperList.undoGroup.title}」</span>
      <button type="button" onClick={() => void paperList.undoDelete()}>撤销</button>
    </div>}
    {isMulti && paperList ? <>
      <MultiPaperCardsView groups={paperList.groups} remainingPapers={paperList.remainingPapers} busy={busy}
        onAdd={openAdd} onEdit={g => { paperList.startEdit(g); setAddModalOpen(true); }}
        onUpdate={paperList.updateGroup} onDelete={id => void paperList.deleteGroup(id)} />
      {paperList.groups.length > 0 && <section className="six-requirements" aria-label="全局命题要求">
        <h3>命题要求<span className="wb-optional"> · 选填，对全部试卷生效</span></h3>
        <ConversationComposer state={state} brief minimal supplementaryAttachments processing={preparation.pending}
          hideEmpty={!!last && !state.text && !state.files.length} onSent={onSubmitted} submitLabel="保存要求" footer={footer} formId={'requirements-' + snapshot.session_id} />
      </section>}
    </> : <div className="six-prepare-grid">
      <fieldset disabled={preparation.pending || state.sending} className="six-materials" aria-label="本次材料">
        <DraftRequirementSources state={state} bookButton={bookButton} />
      </fieldset>
      <section className="six-requirements" aria-label="命题要求"><h3>命题要求</h3>
        {last && !state.text && <details className="six-saved-requirements"><summary>查看已保存的要求</summary><p>{last.text}</p><button disabled={state.role !== 'teacher' || state.busy || preparation.pending} onClick={() => state.setText(last.text)}>修改</button></details>}
        <ConversationComposer state={state} brief minimal supplementaryAttachments processing={preparation.pending} hideEmpty={!!last && !state.text && !state.files.length} onSent={onSubmitted} submitLabel="保存材料" footer={footer} formId={'requirements-' + snapshot.session_id} />
        <PreparationIssue state={state} onDetails={onDetails} onSubmitted={onSubmitted} onRetryUnderstanding={() => void runNext()} onManualContinue={ids => void runManualContinue(ids)} />
      </section>
    </div>}
    {paperList?.error && <p role="alert" className="draft-error">{paperList.error}</p>}
    <footer className="six-footer"><div ref={setFooter} />
      {canManualFooter && <button type="button" className="draft-secondary" disabled={starting || state.busy || state.sending} onClick={() => void runManualContinue(preparation.unreadableFiles)}>手动填写设置</button>}
      <button className="six-primary" disabled={!canProceed || starting || state.busy || state.sending || Boolean(paperList?.busy) || (state.role !== 'teacher' && !preparation.ready)}
        title={!isMulti ? (preparation.reason || undefined) : (!canProceed ? '请先点击上方「添加试卷」' : undefined)}
        onClick={() => void runNext()}>
        {starting ? '正在提交…' : isMulti && paperList?.totalPapers ? `下一步（共 ${paperList.totalPapers} 张） →` : '下一步 →'}
      </button>
    </footer>
    {paperList && <AddMultiPaperModal open={addModalOpen} state={state} editingGroup={paperList.editingGroup}
      remainingPapers={paperList.remainingPapers} busy={paperList.busy} error={paperList.error}
      onAddSingle={async p => Boolean(await paperList.addGroup(p))}
      onUpdateGroup={paperList.updateGroup} onBulkAdd={paperList.bulkAddGroups} onClose={closeModal} />}
  </div>;
}
