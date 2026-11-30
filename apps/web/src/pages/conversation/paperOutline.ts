import type { PaperContent, PaperNode } from '../../types/draftPaper';

export interface OutlineQuestion { node: PaperNode; subquestions: PaperNode[] }
export interface OutlineSection { root: PaperNode; questions: OutlineQuestion[] }

export function nodeChildren(content: PaperContent, parentId: string | null): PaperNode[] {
  return content.nodes.filter(node => node.parent_id === parentId)
    .sort((a, b) => a.order - b.order || a.node_id.localeCompare(b.node_id));
}

export function questionOwner(content: PaperContent, id: string): PaperNode | undefined {
  let node: PaperNode | undefined = content.nodes.find(n => n.node_id === id);
  while (node && !['question', 'subquestion'].includes(node.kind)) {
    const parentId: string | null = node.parent_id;
    node = parentId === null ? undefined : content.nodes.find(n => n.node_id === parentId);
  }
  return node;
}

/** 按卷面顺序遍历大题，返回大题下的题目及其小题；目录与评分共用。 */
export function outlineSections(content: PaperContent): OutlineSection[] {
  const walk = (node: PaperNode, questions: OutlineQuestion[]) => {
    for (const child of nodeChildren(content, node.node_id)) {
      if (child.kind === 'question') {
        questions.push({ node: child,
          subquestions: nodeChildren(content, child.node_id).filter(item => item.kind === 'subquestion') });
      } else walk(child, questions);
    }
  };
  return nodeChildren(content, null).map(root => {
    const questions: OutlineQuestion[] = [];
    walk(root, questions);
    return { root, questions };
  });
}

/** 章节短标题：只取首行，去掉末尾已有的分值括号，由当前方案统一显示分值。 */
export function sectionTitle(text: string): string {
  const first = (text || '').split('\n')[0].trim();
  const stripped = first.replace(/[（(][^（()）]*分[）)]\s*$/, '').trim();
  return stripped || first || '未命名大题';
}

/** 没有题号时的短标签，用于附加分或独立评分项。 */
export function shortNodeLabel(node: PaperNode | undefined, max = 10): string {
  if (!node) return '';
  if (node.number_label) return node.number_label;
  if (node.kind === 'section') return sectionTitle(node.text);
  const head = (node.text || '').split('\n')[0].replace(/[|*#>`]/g, '').trim();
  const cut = head.split(/[：:，。；]/)[0] || head;
  return cut.length > max ? `${cut.slice(0, max)}…` : cut;
}

/** 小问的完整题号；原始标签带括号时直接拼接，否则统一补「（ ）」。 */
export function fullQuestionNumber(parent: string | null | undefined, sub: string | null | undefined): string {
  const label = (sub || '').trim();
  const parentLabel = (parent || '').trim();
  if (!parentLabel) return label || '·';
  if (!label) return parentLabel;
  return /^[（(].*[）)]$/.test(label) ? `${parentLabel}${label}` : `${parentLabel}（${label}）`;
}

/** 题号展示兜底：AI 未填 number_label 时按卷面顺序返回 1-based 序号，避免显示 null 或 ·。 */
export function questionDisplayNumber(content: PaperContent, node: PaperNode | undefined): string {
  if (!node) return '';
  const raw = (node.number_label || '').trim();
  if (raw) return raw;
  if (node.kind === 'question') {
    const questions = outlineSections(content).flatMap(section => section.questions.map(item => item.node));
    const idx = questions.findIndex(item => item.node_id === node.node_id);
    return idx >= 0 ? String(idx + 1) : '';
  }
  if (node.kind === 'subquestion') {
    const siblings = nodeChildren(content, node.parent_id).filter(item => item.kind === 'subquestion');
    const idx = siblings.findIndex(item => item.node_id === node.node_id);
    return idx >= 0 ? `(${idx + 1})` : '';
  }
  return '';
}
