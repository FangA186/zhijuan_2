import { QuestionStyleSummary } from './QuestionStyleSummary';
import { Sparkles, ArrowRight } from 'lucide-react';
import { useRef, useState } from 'react';
import { WorkbenchDialog } from './WorkbenchDialog';
import { DraftTaskStatus } from './DraftTaskStatus';
import type { WorkbenchSnapshot } from '../../types/conversation';
import type { useDraftPaper } from './useDraftPaper';
import { PaperNodeView, nextNodeSelection } from './PaperNodeView';
import { PaperOperationPanel } from './PaperOperationPanel';
import { DraftQuestionOutline, draftSelectionLabel } from './DraftQuestionOutline';
import { DraftWorkspaceTools } from './DraftWorkspaceTools';
import './draftWorkspace.css';
export function DraftPaperStage({ snapshot, draft, onBack, onNext }: {
  snapshot: WorkbenchSnapshot; draft: ReturnType<typeof useDraftPaper>;
  onBack?: () => void; onNext?: () => void;
}) {
  const [editing,setEditing] = useState(false);
  const page = useRef<HTMLDivElement>(null);
  const paper = draft.paper;
  if (!draft.enabled) return <p>先启用先初稿流程。</p>;
  if (!paper) return <p>正在读取初稿状态…</p>;
  const content = paper.content;
  if (!content) return <DraftTaskStatus snapshot={snapshot} />;
  const roots = content.nodes.filter(node => node.parent_id === null).sort((a,b) => a.order-b.order);
  const locate = (id: string) => {
    draft.setSelected([id]);
    const target = Array.from(page.current?.querySelectorAll<HTMLElement>('[data-node-id]') || []).find(el => el.dataset.nodeId === id);
    target?.scrollIntoView({block:'center',behavior:window.matchMedia('(prefers-reduced-motion: reduce)').matches?'instant':'smooth'});
    target?.querySelector<HTMLButtonElement>('button')?.focus({preventScroll:true});
  };
  const partial = content.status !== 'EDITABLE_DRAFT';
  return <div className="draft-workspace-shell"><DraftWorkspaceTools snapshot={snapshot} paper={paper} draft={draft} onEdit={() => setEditing(true)} />
    <div className="draft-workspace-grid"><DraftQuestionOutline content={content} selected={draft.selected} onSelect={locate} />
      <main className="draft-paper-canvas" ref={page} aria-label="试卷编辑区"><div className="draft-paper-meta"><span>{partial?'未完整初稿':'可编辑初稿'}</span><span>内容版本 {content.revision}</span></div>
        {content.completeness_issues.length > 0 && <details className="draft-incomplete" open><summary>当前初稿还有内容待补齐</summary><p>{content.completeness_issues.join('；')}</p></details>}
        <QuestionStyleSummary paper={paper}/><article className="draft-paper-sheet"><h2>{content.title}</h2><p className="draft-paper-subtitle">考试时间：{String(paper.spec.duration_minutes || '待确认')}分钟</p>
          {roots.map(root => <PaperNodeView key={root.node_id} content={content} node={root} selected={draft.selected}
            onSelect={(id, additive) => draft.setSelected(current => nextNodeSelection(current,id,additive))} files={snapshot.files} presentation="paper" />)}
        </article>
      </main>
      <WorkbenchDialog className="wb-edit-dialog" title="点改题目" open={editing} close={()=>setEditing(false)}><button className="wb-edit-close" data-dismiss>关闭</button><aside className="draft-ai-pane" aria-label="AI改卷"><h2><Sparkles size={22} />AI改卷</h2><p className="draft-ai-intro">用一句话告诉我，你想怎么改。</p>
        <div className="draft-selection-scope"><strong>{draftSelectionLabel(content,draft.selected)}</strong>{draft.selected.length > 0 && <button type="button" onClick={() => draft.setSelected([])}>改为整卷</button>}</div>
        <p className="draft-ai-guidance">可以调整难度、替换情境，或修改选项。</p>
        {(draft.error || snapshot.draft_first?.error) && <p role="alert" className="draft-error">{draft.error || snapshot.draft_first?.error}</p>}
        <PaperOperationPanel paper={paper} draft={draft} mode="edit" />
      </aside></WorkbenchDialog>
    </div>
    <footer className="draft-workspace-footer"><button type="button" className="draft-secondary" onClick={onBack}>← 返回基本信息</button>
      <p>{partial?'当前初稿含待核实项，可先修改或按当前内容继续':draft.readOnly?'当前为只读视图，可进入下载页查看文件':'下一步：定稿下载'}</p>
      <button type="button" className="draft-primary" disabled={draft.busy} onClick={async () => {
        if (partial && !draft.readOnly) {
          const ok = await draft.acceptPartial();
          if (ok) onNext?.();
          return;
        }
        onNext?.();
      }}>{partial ? '按当前内容继续' : '题目确认，下一步'} <ArrowRight size={17} /></button>
    </footer>
  </div>;
}
