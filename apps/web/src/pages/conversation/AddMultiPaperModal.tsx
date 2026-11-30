import { useEffect, useRef, useState } from 'react';
import { X } from 'lucide-react';
import type { PaperListGroup, PaperListGroupPayload } from '../../types/paperList';
import type { useConversation } from './useConversation';
import { DraftRequirementSources } from './DraftRequirementSources';
import { GradeBatchInner } from './GradeBatchAddModal';
import { WorkbenchDialog } from './WorkbenchDialog';
import { buildGroupPayloadFromForm, formIsCompleteForGroup } from './paperListStageHelpers';
import './paperList.css';

export function AddMultiPaperModal({
  open, state, editingGroup, remainingPapers, busy, error, onAddSingle, onUpdateGroup, onBulkAdd, onClose,
}: {
  open: boolean;
  state: ReturnType<typeof useConversation>;
  editingGroup: PaperListGroup | null;
  remainingPapers: number;
  busy: boolean;
  error: string;
  onAddSingle: (payload: PaperListGroupPayload) => Promise<boolean>;
  onUpdateGroup: (groupId: string, payload: PaperListGroupPayload) => Promise<boolean>;
  onBulkAdd: (groups: PaperListGroupPayload[]) => Promise<boolean>;
  onClose: () => void;
}) {
  const [tab, setTab] = useState<'single' | 'batch'>('single');
  const [note, setNote] = useState('');
  const [localError, setLocalError] = useState('');
  const bookButton = useRef<HTMLButtonElement>(null);
  const initRef = useRef('');

  useEffect(() => {
    if (!open) { initRef.current = ''; return; }
    const sig = editingGroup ? `edit:${editingGroup.group_id}` : 'add:new';
    if (initRef.current === sig) return;
    initRef.current = sig;
    setTab('single');
    setLocalError('');
    setNote(editingGroup?.prompt_text || '');
    if (editingGroup) {
      const books = editingGroup.curriculum_selection?.textbooks || [];
      void state.saveCurriculumSelection(books.map(b => ({
        material_id: b.material_id, node_ids: b.node_ids, catalogue_hash: b.catalogue_hash,
      })));
    } else if (state.snapshot?.curriculum_selection?.textbooks?.length) {
      void state.saveCurriculumSelection([]);
    }
  }, [open, editingGroup?.group_id]);

  if (!open || !state.snapshot) return null;
  const snapshot = state.snapshot;
  const check = formIsCompleteForGroup(snapshot, 'single', note, state.files);

  const submitSingle = async () => {
    if (busy || state.busy) return;
    if (!check.ok) { setLocalError(check.reason); return; }
    setLocalError('');
    const mode = editingGroup?.mode || 'single';
    const count = editingGroup?.paper_count || 1;
    const payload = buildGroupPayloadFromForm(
      snapshot, mode, count, note, state.files, editingGroup, true, state.uploadPurposeForFile,
    );
    const ok = editingGroup
      ? await onUpdateGroup(editingGroup.group_id, payload)
      : await onAddSingle(payload);
    if (ok) {
      state.setFiles([]);
      await state.load(snapshot.session_id);
      onClose();
    }
  };

  return <WorkbenchDialog title={editingGroup ? '编辑试卷' : '添加试卷'} close={onClose}
    className={`draft-tool-dialog ${tab === 'batch' ? 'pl-grade-dialog' : 'pl-add-dialog'}`}>
    <header className="draft-dialog-heading">
      <div className="pl-modal-head-left">
        <h2>{editingGroup ? '编辑试卷' : '添加试卷'}</h2>
        {!editingGroup && <div className="pl-seg" role="tablist" aria-label="添加方式">
          <button type="button" role="tab" aria-selected={tab === 'single'}
            className={`pl-seg-btn${tab === 'single' ? ' is-active' : ''}`} onClick={() => setTab('single')}>逐份添加</button>
          <button type="button" role="tab" aria-selected={tab === 'batch'}
            className={`pl-seg-btn${tab === 'batch' ? ' is-active' : ''}`} onClick={() => setTab('batch')}>按年级／册次批量添加</button>
        </div>}
      </div>
      <button type="button" data-dismiss aria-label="关闭添加试卷"><X size={18} /></button>
    </header>
    {tab === 'batch' && !editingGroup ? (
      <GradeBatchInner hideHeading remainingPapers={remainingPapers} busy={busy} error={error}
        onSubmit={async groups => {
          const ok = await onBulkAdd(groups);
          if (ok) onClose();
          return ok;
        }} onClose={onClose} />
    ) : <>
      <div className="batch-modal-body pl-add-body">
        <DraftRequirementSources state={state} bookButton={bookButton} />
        <label className="pl-add-note">
          <span>本组补充要求（可选）</span>
          <textarea rows={2} maxLength={1000} value={note} disabled={busy || state.busy}
            onChange={e => setNote(e.target.value)} placeholder="可选，如侧重基础运算、结合生活情景等" />
        </label>
        {(localError || error) && <p role="alert" className="draft-error">{localError || error}</p>}
      </div>
      <footer className="batch-modal-foot">
        <span className="batch-muted" style={{ marginRight: 'auto' }}>添加后可在卡片下方按需开启「分单元出卷」或「出多张卷」</span>
        <button type="button" onClick={onClose}>取消</button>
        <button type="button" className="six-primary" disabled={busy || state.busy || !check.ok}
          onClick={() => void submitSingle()}>{editingGroup ? '保存修改' : '确认添加'}</button>
      </footer>
    </>}
  </WorkbenchDialog>;
}
