import { PaperText } from './PaperText';
import { questionDisplayNumber } from './paperOutline';
import type { PaperContent, PaperNode } from '../../types/draftPaper';
import type { WorkbenchFile } from '../../types/conversation';

export function PaperNodeView({ content, node, selected, onSelect, files, presentation = 'tree' }: {
  content: PaperContent; node: PaperNode; selected: string[];
  onSelect: (id: string, additive?: boolean) => void; files: WorkbenchFile[]; presentation?: 'tree' | 'paper';
}) {
  const children = content.nodes.filter(item => item.parent_id === node.node_id)
    .sort((a, b) => a.order - b.order || a.node_id.localeCompare(b.node_id));
  const active = selected.includes(node.node_id);
  const file = node.asset ? files.find(item => item.id === node.asset?.asset_id) : null;
  const rawText = (node.text || '').trimStart();
  const num = (node.number_label || '').trim();
  const cleanText = !num ? node.text : node.kind === 'question'
    ? rawText.replace(new RegExp(`^(?:第\\s*${num.replace(/[.*+?^${}()|[\]\\]/g, '\\$&')}\\s*题|${num.replace(/[.*+?^${}()|[\]\\]/g, '\\$&')}\\s*[.．、)）])\\s*`), '')
    : node.kind === 'section' && rawText.startsWith(num) ? rawText
    : node.kind === 'option' && new RegExp(`^${num.replace(/[.*+?^${}()|[\]\\]/g, '\\$&')}\\s*[.．、)）]`).test(rawText) ? rawText
    : node.text;
  const prefix = !num ? '' : node.kind === 'question' ? `第${num}题` : node.kind === 'option'
    ? (cleanText === rawText && new RegExp(`^${num.replace(/[.*+?^${}()|[\]\\]/g, '\\$&')}\\s*[.．、)）]`).test(rawText) ? '' : `${num}.`)
    : node.kind === 'section' && rawText.startsWith(num) ? '' : num;
  const label = [prefix, cleanText].filter(Boolean).join(' ');
  const kinds: Record<string,string> = {section:'章节', question:'题目', subquestion:'小问', option:'选项', shared_material:'材料', paragraph:'段落', image:'图片', answer_space:'答题区'};
  if (node.kind === 'answer_space' && /^[\s_＿─—作答区域：:]*$/.test(node.text)) {
    const rows = Math.max(3, node.text.split('\n').filter(line => /[_＿─—]{3}/.test(line)).length);
    return <div data-node-id={node.node_id} aria-label="作答留白" style={{ minHeight: rows * 24 }} />;
  }
  return <div className={presentation === 'paper' ? `paper-node paper-node--${node.kind}${active ? ' is-selected' : ''}` : 'ml-0 border-l border-zinc-100 pl-2'}>
    {presentation === 'paper' && active && <span className="paper-selection-tag">已选{node.kind === 'question' ? `第${questionDisplayNumber(content, node) || '1'}题` : kinds[node.kind]}</span>}
    <div data-node-id={node.node_id} className={presentation === 'paper' ? 'paper-node-content' : `rounded-lg p-2 ${active ? 'bg-emerald-50 ring-1 ring-emerald-600' : ''}`}>
      <button type="button" onClick={event => onSelect(node.node_id, event.shiftKey || event.metaKey || event.ctrlKey)} aria-pressed={active} aria-label={`${kinds[node.kind] || node.kind}${label || node.number_label || '内容'}`}
        className="block w-full whitespace-pre-wrap text-left text-sm leading-6">
        {presentation !== 'paper' && <span className="mr-2 text-xs text-zinc-400">{kinds[node.kind] || node.kind}</span>}{label ? <PaperText text={label} /> : <span className="text-zinc-400">{node.kind === 'image' ? '配图' : node.node_id}</span>}
      </button>
      {node.kind === 'shared_material' && children.some(child => child.kind === 'question' && !child.text.trim()) && <p className="mt-1 text-xs text-zinc-500">下方题号对应文中的空格。修改短文或空格所在句子时，请选中这段材料。</p>}
      {node.asset && <div className="mt-2">
        {file?.download_url ? <img src={file.download_url} alt={node.asset.alt_text || '题目图片'}
          className="max-h-72 max-w-full object-contain" /> : <p className="text-amber-800">图片资产待核对：{node.asset.alt_text || node.asset.asset_id}</p>}
      </div>}
      {presentation !== 'paper' && node.kind === 'answer_space' && <div className="mt-2 space-y-3" aria-label="答题区">
        {[0, 1, 2, 3].map(line => <div key={line} className="border-b border-zinc-300" />)}
      </div>}
    </div>
    <div className={presentation === 'paper' && children.length > 0 && children.every(c => c.kind === 'option') ? 'paper-option-grid' : undefined}>{children.map(child => <PaperNodeView key={child.node_id} content={content} node={child}
      selected={selected} onSelect={onSelect} files={files} presentation={presentation} />)}</div>
  </div>;
}

export function selectionPath(content: PaperContent, selected: string[]) {
  if (!selected.length) return '整卷';
  const byId = new Map(content.nodes.map(node => [node.node_id, node]));
  return selected.map(id => {
    const parts: string[] = [];
    let current = byId.get(id);
    while (current) {
      parts.unshift(current.kind === 'question' ? `第${questionDisplayNumber(content, current) || '1'}题` : current.number_label ? `第${current.number_label}题` : current.kind);
      current = current.parent_id ? byId.get(current.parent_id) : undefined;
    }
    return parts.join(' → ');
  }).join('；');
}

export function nextNodeSelection(current: string[], id: string, additive = false) {
  return additive ? current.includes(id) ? current.filter(value => value !== id) : [...current,id] : [id];
}
