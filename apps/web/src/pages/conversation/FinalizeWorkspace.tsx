import { usePreviewAnnotations } from './usePreviewAnnotations';
import './previewAnnotations.css';
import { useEffect, useState } from 'react';
import { FinalizeFiles } from './FinalizeDownloads';
import { ArrowLeft } from 'lucide-react';
import type { WorkbenchSnapshot } from '../../types/conversation';
import type { useDraftPaper } from './useDraftPaper';
import { FinalizePreview } from './FinalizePreview';
import { FinalizeSteps } from './FinalizeSteps';
import { ListeningAudioPanel } from './ListeningAudioPanel';
import { UnifiedAiModifyPanel } from './UnifiedAiModifyPanel';
import { finalizeState, savedLayoutMode } from './finalizeState';
import './finalizeWorkspace.css';

export function FinalizeWorkspace({ snapshot, draft, onBack, onEdit }: {
  snapshot: WorkbenchSnapshot; draft: ReturnType<typeof useDraftPaper>; onBack: () => void; onEdit: () => void;
}) {
  const paper = draft.paper!;
  const [finalInstruction, setFinalInstruction] = useState('');
  const [sideTab, setSideTab] = useState<'confirm' | 'annotate'>('confirm');
  useEffect(() => { setFinalInstruction(''); setSideTab('confirm'); }, [snapshot.session_id]);
  const annotations = usePreviewAnnotations(snapshot.session_id, paper);
  useEffect(() => { if (annotations.enabled) setSideTab('annotate'); }, [annotations.enabled]);
  const pdfSource = draft.pdfReference;
  const actualMode = savedLayoutMode(paper, pdfSource);
  const mode = actualMode === 'standard' ? (pdfSource ? 'pdf' : 'reference') : actualMode;
  const [unscored, setUnscored] = useState(paper.scoring?.status === 'NOT_APPLICABLE');
  useEffect(() => { setUnscored(paper.scoring?.status === 'NOT_APPLICABLE'); }, [snapshot.session_id]);
  const state = finalizeState(paper, mode, unscored);
  const confirmId = state.confirmation?.confirmation_id;
  const key = 'workbench-preview:' + snapshot.session_id;
  const [previewId, setPreviewId] = useState(() => sessionStorage.getItem(key));
  const files = !!confirmId && previewId !== confirmId;
  const switchView = () => {
    const next = files ? confirmId! : '';
    setPreviewId(next);
    sessionStorage.setItem(key, next);
  };

  return <div className="final-workspace">
    <header className="final-page-heading">
      <h2>{files ? state.artifacts.length ? '定稿文件' : '生成定稿文件' : '定稿与下载'}</h2>
      {files && <div className="final-heading-actions">
        <button type="button" className="primary" onClick={onEdit}>返回编辑</button>
      </div>}
    </header>
    {draft.error && <div className="final-error" role="alert"><strong>请核对本次操作结果</strong><p>{draft.error}</p><button type="button" onClick={() => void draft.refresh()}>重新读取当前状态</button></div>}
    {files ? <FinalizeFiles state={state} draft={draft} snapshot={snapshot} /> : <div className="final-workspace-grid">
      <FinalizePreview source={draft.reference} sessionId={snapshot.session_id} mode={mode} state={state} inspection={0} onFiles={switchView} annotations={annotations} paper={paper} readOnly={draft.readOnly || draft.busy}
        onEditPaper={onEdit} files={snapshot.files} />
      <div className="final-side-column">
        <div className="final-side-tabs" role="tablist" aria-label="右侧操作切换">
          <button type="button" role="tab" aria-selected={sideTab === 'confirm'}
            onClick={() => { setSideTab('confirm'); annotations.setEnabled(false); }}>生成与定稿</button>
          <button type="button" role="tab" aria-selected={sideTab === 'annotate'}
            onClick={() => setSideTab('annotate')}>
            AI 标注修改{annotations.notes.length > 0 ? ` (${annotations.notes.length})` : ''}
          </button>
        </div>
        {sideTab === 'annotate'
          ? <UnifiedAiModifyPanel paper={paper} draft={draft} annotations={annotations}
              instruction={finalInstruction} onInstruction={setFinalInstruction} />
          : <>
              <FinalizeSteps paper={paper} draft={draft} mode={mode} state={state} unscored={unscored} onUnscored={setUnscored} onScoring={onBack} onFiles={switchView} />
              {paper.content?.listening && <ListeningAudioPanel snapshot={snapshot} paper={paper} onRefresh={draft.refresh} />}
            </>}
      </div>
    </div>}
    <footer className="final-page-footer">
      {!files && <button type="button" onClick={onBack}><ArrowLeft size={16} />返回初稿编辑</button>}
      {confirmId && <button onClick={switchView}>{files ? '返回核对预览' : '查看定稿文件'}</button>}
    </footer>
  </div>;
}
