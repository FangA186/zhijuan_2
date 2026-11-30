import { useEffect, useRef } from 'react';
import type { ChapterTreeNode } from '../../types/spec';
import { checkboxState, toggleChapter } from './chapterCheckboxes';

function NodeCheckbox({ node, selected, onToggle, disabled }: {node:ChapterTreeNode;selected:string[];onToggle:(checked:boolean)=>void;disabled?:boolean}) {
  const input=useRef<HTMLInputElement>(null);const status=checkboxState(node,selected);
  useEffect(()=>{if(input.current)input.current.indeterminate=status==='partial';},[status]);
  return <input ref={input} type="checkbox" aria-label={`勾选${node.title}`} aria-checked={status==='partial'?'mixed':status==='all'}
    checked={status==='all'} disabled={disabled} onChange={event=>onToggle(event.target.checked)}
    className="mt-3 h-4 w-4 shrink-0 accent-emerald-700" />;
}
export function ChapterCheckboxTree({ nodes, tree=nodes, selected, onChange, disabled, depth=0 }: {
  nodes:ChapterTreeNode[];tree?:ChapterTreeNode[];selected:string[];onChange:(ids:string[])=>void;disabled?:boolean;depth?:number;
}) {
  return <ul className={depth?'ml-3 border-l border-zinc-200 pl-3':'space-y-1'}>
    {nodes.map(node=><li key={node.id} className="flex items-start gap-3">
      <NodeCheckbox node={node} selected={selected} disabled={disabled} onToggle={checked=>onChange(toggleChapter(tree,node,selected,checked))}/>
      {node.child_nodes?.length ? <details className="min-w-0 flex-1" open={depth===0}>
        <summary className="cursor-pointer rounded py-2 font-medium hover:text-emerald-800">{node.title}</summary>
        <ChapterCheckboxTree nodes={node.child_nodes} tree={tree} selected={selected} onChange={onChange} disabled={disabled} depth={depth+1}/>
      </details> : <span className="min-w-0 py-2 text-sm">{node.title}</span>}
    </li>)}
  </ul>;
}
