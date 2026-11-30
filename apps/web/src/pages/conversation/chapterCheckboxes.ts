import type { ChapterTreeNode } from '../../types/spec';
export function leafIds(nodes: ChapterTreeNode[]): string[] {
  return nodes.flatMap(node => node.child_nodes?.length ? leafIds(node.child_nodes) : [node.id]);
}
export function checkboxState(node: ChapterTreeNode, selected: string[]): 'all' | 'partial' | 'none' {
  const leaves=leafIds([node]); const count=leaves.filter(id=>selected.includes(id)).length;
  return count===leaves.length ? 'all' : count ? 'partial' : 'none';
}
export function toggleChapter(tree: ChapterTreeNode[], node: ChapterTreeNode, selected: string[], checked: boolean): string[] {
  const next=new Set(selected);
  leafIds([node]).forEach(id=>checked ? next.add(id) : next.delete(id));
  return leafIds(tree).filter(id=>next.has(id));
}
