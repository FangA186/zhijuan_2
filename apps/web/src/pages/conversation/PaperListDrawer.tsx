import { ArrowRight, Pencil, Trash2, X } from 'lucide-react';
import type { PaperListGroup } from '../../types/paperList';
import './paperList.css';

const MODE_LABELS: Record<string, string> = {
  single: '单张试卷',
  parallel: '平行卷',
  unit_series: '分单元出卷',
};

function groupScopeText(group: PaperListGroup) {
  const books = group.curriculum_selection?.textbooks || [];
  if (!books.length) return group.reference_file?.name || '自定义材料';
  const ed = books[0].dims?.zxxbb?.name;
  const units = group.unit_summaries.map(u => u.title).join('、') || '全册/已选章节';
  return ed ? `${ed} · ${units}` : units;
}

export function PaperListDrawer({ open, groups, totalPapers, hasUnsavedForm, undoGroup, busy, onEdit, onDelete, onUndo, onClose, onProceed }: {
  open: boolean;
  groups: PaperListGroup[];
  totalPapers: number;
  hasUnsavedForm: boolean;
  undoGroup: PaperListGroup | null;
  busy: boolean;
  onEdit: (group: PaperListGroup) => void;
  onDelete: (groupId: string) => void;
  onUndo: () => void;
  onClose: () => void;
  onProceed: () => void;
}) {
  if (!open) return null;
  return <div className="pl-drawer-backdrop" onClick={e => { if (e.target === e.currentTarget) onClose(); }}>
    <aside className="pl-drawer" role="dialog" aria-modal="true" aria-label="试卷清单">
      <header className="pl-drawer-head">
        <div className="pl-drawer-title">
          <h3>试卷清单</h3>
          <span className="pl-drawer-pill">{groups.length} 组 · 共 {totalPapers} 张</span>
        </div>
        <button type="button" className="wb-icon-button" aria-label="关闭试卷清单" onClick={onClose}><X size={18} /></button>
      </header>

      <div className="pl-drawer-body">
        {undoGroup && <div className="pl-undo-bar" role="status">
          <span>已移除「{undoGroup.title}」</span>
          <button type="button" disabled={busy} onClick={onUndo}>撤销</button>
        </div>}
        {!groups.length ? <p className="batch-muted">清单暂无试卷，请在左侧选好教材与出卷方式后点击「加入清单」。</p>
          : groups.map(group => <article key={group.group_id} className="pl-group-card">
            <div className="pl-group-top">
              <div className="pl-group-name">
                <span>{group.title}</span>
                <span className={`pl-tag${group.mode === 'single' ? ' is-neutral' : ''}`}>
                  {MODE_LABELS[group.mode] || group.mode}
                </span>
              </div>
              <div className="pl-group-ops">
                <strong style={{ fontSize: 13, marginRight: 4 }}>{group.paper_count} 张</strong>
                <button type="button" aria-label={`编辑${group.title}`} title="编辑此组" disabled={busy}
                  onClick={() => onEdit(group)}><Pencil size={14} /></button>
                <button type="button" aria-label={`移除${group.title}`} title="移除此组" disabled={busy}
                  onClick={() => onDelete(group.group_id)}><Trash2 size={14} /></button>
              </div>
            </div>
            <div className="pl-group-scope">{groupScopeText(group)}</div>
            {group.mode === 'unit_series' && group.unit_summaries.length > 0 && (
              <details className="pl-group-units">
                <summary>查看各张章节（{group.unit_summaries.length} 张）</summary>
                <div style={{ marginTop: 4 }}>{group.unit_summaries.map((u, i) => `${i + 1}. ${u.title}`).join(' · ')}</div>
              </details>
            )}
            {group.prompt_text && <div className="pl-group-req">{group.prompt_text}</div>}
          </article>)}
      </div>

      <footer className="pl-drawer-foot">
        <div className="pl-drawer-summary">
          <strong>共 {totalPapers} 张试卷</strong>
          <span>{hasUnsavedForm ? `仅使用已保存的 ${totalPapers} 张，未加入内容存为草稿` : `${groups.length} 组已保存`}</span>
        </div>
        <button type="button" className="six-primary" disabled={busy || totalPapers < 1} onClick={onProceed}>
          <span>去考试设置</span><ArrowRight size={14} style={{ display: 'inline', marginLeft: 4 }} />
        </button>
      </footer>
    </aside>
  </div>;
}
