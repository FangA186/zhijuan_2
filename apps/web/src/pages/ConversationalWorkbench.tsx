import { WorkbenchWelcome } from './conversation/WorkbenchWelcome';
import { WorkbenchDialog } from './conversation/WorkbenchDialog';
import { WorkbenchTaskOverlay } from './conversation/WorkbenchTaskOverlay';
import { WorkbenchTopbar } from './conversation/WorkbenchTopbar';
import { useEffect, useRef, useState } from 'react';
import type { GeneratedCandidate } from '../types/candidate';
import type { WorkbenchSnapshot } from '../types/conversation';
import { ExportModal } from '../components/ExportModal';
import { api } from '../lib/api';
import { useConversation } from './conversation/useConversation';
import { ConversationHistory } from './conversation/ConversationHistory';
import { WorkbenchFlow } from './conversation/WorkbenchFlow';
import { PaperListContext } from './conversation/PaperListContext';
import { usePaperList } from './conversation/usePaperList';

export function ConversationalWorkbench() {
  const state = useConversation();
  const [entryPending,setEntryPending] = useState(false);
  const homepage = entryPending || (!state.snapshot && !new URLSearchParams(location.search).get('session'));
  const leavingHome = useRef(false);
  useEffect(()=>{
    if (leavingHome.current && !entryPending && state.snapshot) document.getElementById('wb-first-title')?.focus({preventScroll:true});
    leavingHome.current = entryPending;
  },[entryPending,state.snapshot]);
  const [sidebar, setSidebar] = useState(false);
  const [exportData, setExportData] = useState<{ type: 'student_pdf' | 'teacher_pdf' | 'json'; candidates: GeneratedCandidate[] } | null>(null);

  const handledExport = useRef('');
  const { snapshot, busy, error } = state;
  const paperList = usePaperList(snapshot?.session_id, Boolean(!homepage && snapshot?.workflow_mode === 'draft_first_v1'));
  const spec = snapshot?.spec;
  const railLayout = {
    prepare: (templateId: string) => snapshot
      ? api.prepareReferenceLayout(snapshot.session_id, templateId, snapshot.version, crypto.randomUUID())
        .then(async () => { await state.load(); })
      : Promise.resolve(),
    render: (item: NonNullable<WorkbenchSnapshot['reference_layout']>) => snapshot
      ? api.renderReferenceLayout(snapshot.session_id, snapshot.version, item, crypto.randomUUID())
        .then(async () => { await state.load(); })
      : Promise.resolve(),
    adaptOverflow: (item: NonNullable<WorkbenchSnapshot['reference_layout']>) => snapshot
      ? api.adaptReferenceLayoutOverflow(snapshot.session_id, snapshot.version, item, crypto.randomUUID())
        .then(async () => { await state.load(); })
      : Promise.resolve(),
  };

  useEffect(() => {
    const request = [...(snapshot?.messages || [])].reverse().find(item => item.execution?.export_type);
    if (!request?.execution?.export_type || request.id === handledExport.current) return;
    handledExport.current = request.id;
    void api.getCandidates().then(candidates => setExportData({ type: request.execution!.export_type!, candidates }))
      .catch(() => { state.load(); });
  }, [snapshot?.messages, state.load]);

  return (
    <PaperListContext.Provider value={paperList}>
    <div data-workbench={homepage || !snapshot ? 'draft_first_v1' : snapshot.workflow_mode} className="flex h-dvh min-h-0 overflow-hidden bg-zinc-50/70 font-sans text-zinc-900">
      {sidebar && <WorkbenchDialog title="历史试卷" className="wb-history" close={()=>setSidebar(false)}>
        <ConversationHistory state={state} onClose={()=>setSidebar(false)} />
      </WorkbenchDialog>}
      <div className="flex min-w-0 flex-1 flex-col">
        <WorkbenchTopbar state={state} homepage={homepage} onHistory={() => setSidebar(true)} />

        {error && (
          <div role="alert" className="shrink-0 border-b border-zinc-300 bg-zinc-100 px-4 py-2.5 text-xs leading-5 text-zinc-900 font-medium">
            {error}
          </div>
        )}

        <WorkbenchTaskOverlay state={state}/>
        {homepage ? <WorkbenchWelcome state={state} onStarting={setEntryPending} /> : !snapshot ? <main aria-live="polite" className="p-6">{busy ? '正在读取试卷…' : '可通过重新读取或历史试卷继续。'}</main> : <WorkbenchFlow state={state} layout={railLayout} onExport={type => {
          if (!exportData) void api.getCandidates().then(candidates => setExportData({ type, candidates }));
          else setExportData({ ...exportData, type });
        }} />}
      </div>

      {exportData && spec && (
        <ExportModal
          isOpen
          onClose={() => setExportData(null)}
          spec={spec}
          candidates={exportData.candidates}
          initialExportType={exportData.type}
          blockedReason={snapshot?.task?.status !== 'COMPLETED' ? '当前命题任务未完整完成，不能打印或导出成卷。' : undefined}
        />
      )}
    </div>
    </PaperListContext.Provider>
  );
}

import './conversation/workbenchTheme.css';
