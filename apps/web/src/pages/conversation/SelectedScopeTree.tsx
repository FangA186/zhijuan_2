import type { SelectedDirectoryNode } from '../../types/curriculumSelection';
export function SelectedScopeTree({nodes}:{nodes:SelectedDirectoryNode[]}) {
  return <ul className="ml-3 border-l border-zinc-200 pl-3 text-sm">{nodes.map(node=><li key={node.node_id} className="py-1">
    {node.title}{node.selection==='partial' && <span className="ml-2 text-xs text-amber-800">部分选中</span>}
    {!!node.children.length && <SelectedScopeTree nodes={node.children}/>}
  </li>)}</ul>;
}
