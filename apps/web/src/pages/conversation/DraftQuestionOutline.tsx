import type { PaperContent } from '../../types/draftPaper';
import { outlineSections, questionDisplayNumber, questionOwner } from './paperOutline';
export { questionOwner } from './paperOutline';
export function draftSelectionLabel(content: PaperContent, ids: string[]) {
  if (!ids.length) return '整份试卷';
  if (ids.length > 1) return `已选 ${ids.length} 项内容`;
  const node = content.nodes.find(n => n.node_id === ids[0]);
  const owner = questionOwner(content, ids[0]);
  if (!node) return '整份试卷';
  const ownerNum = questionDisplayNumber(content, owner);
  return owner ? `第${ownerNum}题${node.kind === 'option' ? ` · ${node.number_label || ''}选项` : ' · 整道题'}`
    : ({section:'大题',shared_material:'材料',paragraph:'段落',answer_space:'答题区',image:'图片'} as Record<string,string>)[node.kind] || '已选内容';
}
export function DraftQuestionOutline({ content, selected, onSelect }: {
  content: PaperContent; selected: string[]; onSelect: (id: string) => void;
}) {
  const sections = outlineSections(content);
  const totalQuestions = sections.reduce((sum, item) => sum + item.questions.length, 0);
  const selectedQuestions = new Set(selected.map(id => questionOwner(content,id)?.node_id));
  return <aside className="draft-outline" aria-label="试卷目录">
    <div className="draft-outline-head"><h3>试卷目录</h3><span className="draft-outline-total">共 {totalQuestions} 题</span></div>
    {sections.map(({ root, questions }) => <section key={root.node_id}><h4>{root.text.split('\n')[0] || '未命名大题'}<small>{questions.length} 题</small></h4>
      <div className="draft-number-grid">{questions.map(({ node: q }) => {
        const displayNum = questionDisplayNumber(content, q);
        return <button key={q.node_id} type="button"
          aria-label={`定位第${displayNum}题`} aria-pressed={selectedQuestions.has(q.node_id)}
          onClick={() => onSelect(q.node_id)}>{displayNum || '·'}</button>;
      })}</div></section>)}
  </aside>;
}
