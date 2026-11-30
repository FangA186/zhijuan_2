import type { WorkbenchFile } from '../../types/conversation';
import type { DraftPaper } from '../../types/draftPaper';
import { PaperNodeView } from './PaperNodeView';

export function PreviewFallbackPaper({ paper, files, onBack }: {
  paper: DraftPaper; files?: WorkbenchFile[]; onBack?: () => void;
}) {
  const content = paper.content;
  if (!content) return null;
  const roots = content.nodes.filter(node => node.parent_id === null).sort((a, b) => a.order - b.order);
  return <div className="space-y-3 rounded-lg bg-white p-4 text-left text-zinc-900">
    <div className="flex flex-wrap items-center justify-between gap-2 border-b border-zinc-200 pb-2">
      <span className="text-xs font-medium text-zinc-700">当前题面视图（非原版式 Word）</span>
      {onBack && <button type="button" className="text-xs underline" onClick={onBack}>返回错误提示</button>}
    </div>
    <article className="draft-paper-sheet">
      <h4>{content.title}</h4>
      {roots.map(root => <PaperNodeView key={root.node_id} content={content} node={root}
        selected={[]} onSelect={() => {}} files={files || []} presentation="paper" />)}
    </article>
  </div>;
}
