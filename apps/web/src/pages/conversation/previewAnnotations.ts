import type { DraftPaper } from '../../types/draftPaper';
export interface AnnotationBox { x: number; y: number; width: number; height: number }
export interface PreviewAnnotation {
  id: string; revision: number; source: string; page: number; box: AnnotationBox;
  nodeIds: string[]; quote: string; comment: string; scope: 'content' | 'document';
}
export interface AnnotationRequest { count: number; blocked: boolean; instruction: string; targetIds: string[] }
export function normalizedBox(a: {x:number;y:number}, b: {x:number;y:number}, rect: {left:number;top:number;width:number;height:number}): AnnotationBox {
  const x = (v:number) => Math.max(0, Math.min(1, (v - rect.left) / rect.width));
  const y = (v:number) => Math.max(0, Math.min(1, (v - rect.top) / rect.height));
  return {x:Math.min(x(a.x),x(b.x)),y:Math.min(y(a.y),y(b.y)),width:Math.abs(x(a.x)-x(b.x)),height:Math.abs(y(a.y)-y(b.y))};
}
export function annotationRequest(notes: PreviewAnnotation[], revision: number, source: string, paper: DraftPaper): AnnotationRequest {
  const known = new Set(paper.content?.nodes.map(n => n.node_id));
  const blocked = !source || notes.some(n => n.revision !== revision || n.source !== source || !n.comment.trim()
    || n.scope === 'content' && (!n.nodeIds.length || n.nodeIds.some(id => !known.has(id))));
  return {count:notes.length, blocked, targetIds:notes.some(n => n.scope === 'document') ? [] : [...new Set(notes.flatMap(n => n.nodeIds))],
    instruction:notes.length ? '请按以下试卷预览批注修改。坐标为浏览器预览页的归一化坐标，不是PDF页码。以稳定节点ID及引用内容定位；只处理批注要求，不能确定时提出问题。\n'
      + JSON.stringify(notes.map((n,index) => ({annotation:index+1,content_revision:n.revision,preview_page:n.page,
        region:n.box,scope:n.scope,target_node_ids:n.nodeIds,quoted_content:n.quote,comment:n.comment}))) : ''};
}
