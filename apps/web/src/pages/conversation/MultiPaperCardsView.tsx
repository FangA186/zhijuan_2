import { useState } from 'react';
import { BookOpen, FileText, Pencil, Plus, Trash2 } from 'lucide-react';
import { api } from '../../lib/api';
import type { PaperListGroup, PaperListGroupPayload } from '../../types/paperList';
import { flattenPrimaryUnits } from './batchDraftHelpers';
import './paperList.css';

function GroupThumb({ materialId, title }: { materialId?: string; title: string }) {
  const [failed, setFailed] = useState(false);
  if (!materialId || failed) {
    return <div className="pl-card-thumb is-fallback" aria-hidden="true"><BookOpen size={20} strokeWidth={1.5} /></div>;
  }
  return <div className="pl-card-thumb">
    <img src={api.resolveTemplateUrl(`/v1/curriculum/covers/${encodeURIComponent(materialId)}.jpg`)}
      alt={`${title}封面`} onError={() => setFailed(true)} />
  </div>;
}

function toPayload(g: PaperListGroup, patch: Partial<PaperListGroupPayload>): PaperListGroupPayload {
  return {
    mode: g.mode,
    paper_count: g.paper_count,
    title: g.title,
    curriculum_selection: g.curriculum_selection,
    unit_node_ids: g.unit_node_ids,
    unit_summaries: g.unit_summaries,
    reference_file: g.reference_file,
    attachments: g.attachments,
    prompt_text: g.prompt_text,
    group_settings: g.group_settings,
    reset_form: false,
    ...patch,
  };
}

export function MultiPaperCardsView({
  groups, remainingPapers, busy, onAdd, onEdit, onUpdate, onDelete,
}: {
  groups: PaperListGroup[];
  remainingPapers: number;
  busy: boolean;
  onAdd: () => void;
  onEdit: (g: PaperListGroup) => void;
  onUpdate: (groupId: string, payload: PaperListGroupPayload) => Promise<boolean>;
  onDelete: (groupId: string) => void;
}) {
  if (!groups.length) {
    return <div className="pl-multi-wrap">
      <button type="button" className="pl-add-empty" disabled={busy} onClick={onAdd}>
        <span className="pl-add-circle" aria-hidden="true"><Plus size={26} strokeWidth={1.8} /></span>
        <strong>添加试卷</strong>
        <small>选择教材与参考卷，支持逐份添加或按年级批量添加</small>
      </button>
    </div>;
  }

  return <div className="pl-multi-wrap" aria-label="多张试卷列表">
    {groups.map(g => {
      const books = g.curriculum_selection?.textbooks || [];
      const units = g.unit_summaries?.length
        ? g.unit_summaries
        : flattenPrimaryUnits(g.curriculum_selection).map(u => ({ node_id: u.scope_node_ids[0] || u.node_id || '', title: u.title })).filter(u => u.node_id);
      const maxForGroup = remainingPapers + g.paper_count;
      const canUnit = units.length > 0 && units.length <= maxForGroup;
      const canMulti = maxForGroup >= 2;
      const unitActive = g.mode === 'unit_series';
      const multiActive = g.mode === 'parallel';

      const toggleUnit = () => {
        if (busy) return;
        if (unitActive) void onUpdate(g.group_id, toPayload(g, { mode: 'single', paper_count: 1 }));
        else if (canUnit) void onUpdate(g.group_id, toPayload(g, {
          mode: 'unit_series', paper_count: units.length,
          unit_node_ids: units.map(u => u.node_id), unit_summaries: units,
        }));
      };

      const toggleMulti = () => {
        if (busy) return;
        if (multiActive) void onUpdate(g.group_id, toPayload(g, { mode: 'single', paper_count: 1 }));
        else if (canMulti) void onUpdate(g.group_id, toPayload(g, { mode: 'parallel', paper_count: 2 }));
      };

      const setMultiCount = (next: number) => {
        if (busy) return;
        const clamped = Math.max(2, Math.min(maxForGroup, Math.round(next) || 2));
        if (clamped !== g.paper_count) void onUpdate(g.group_id, toPayload(g, { mode: 'parallel', paper_count: clamped }));
      };

      const scopeText = books.length > 1
        ? books.map(b => b.title).join(' + ')
        : units.length > 0 ? `已选 ${units.length} 个单元` : books.length === 1 ? '整册教材' : '未选教材';

      return <article key={g.group_id} className="pl-paper-card">
        <div className="pl-paper-card-top">
          <GroupThumb materialId={books[0]?.material_id} title={g.title} />
          <div className="pl-paper-card-info">
            <div className="pl-paper-card-title">
              <strong>{g.title}</strong>
              {books.length > 1 && <span className="pl-tag">合考 {books.length} 本</span>}
            </div>
            <div className="pl-paper-card-meta">
              <span>{scopeText}</span>
              {g.reference_file?.name && <span className="pl-meta-ref"><FileText size={12} aria-hidden="true" />参考卷：{g.reference_file.name}</span>}
            </div>
            {g.prompt_text && <p className="pl-paper-card-note">{g.prompt_text}</p>}
          </div>
          <div className="pl-paper-card-right">
            <span className="pl-count-badge">{g.paper_count} 张</span>
            <div className="pl-group-ops">
              <button type="button" aria-label={`编辑 ${g.title}`} title="修改教材或参考卷" disabled={busy} onClick={() => onEdit(g)}><Pencil size={14} /></button>
              <button type="button" aria-label={`删除 ${g.title}`} title="移除" disabled={busy} onClick={() => onDelete(g.group_id)}><Trash2 size={14} /></button>
            </div>
          </div>
        </div>
        <div className="pl-card-options" aria-label={`${g.title} 出卷选项`}>
          <span className="pl-opt-label">可选：</span>
          <label className={`pl-opt-toggle${unitActive ? ' is-checked' : ''}${!unitActive && !canUnit ? ' is-disabled' : ''}`}
            title={!unitActive && !canUnit ? (units.length > maxForGroup ? `单元数（${units.length}）超过剩余额度（${maxForGroup}）` : '需先选择教材及单元') : '按所选单元每单元各出 1 张'}>
            <input type="checkbox" checked={unitActive} disabled={busy || (!unitActive && !canUnit)} onChange={toggleUnit} />
            <span>分单元出卷{units.length > 0 ? `（${units.length} 单元）` : ''}</span>
          </label>
          <label className={`pl-opt-toggle pl-opt-multi${multiActive ? ' is-checked' : ''}${!multiActive && !canMulti ? ' is-disabled' : ''}`}
            title={!multiActive && !canMulti ? '剩余张数不足，无法展开为多张' : `${g.title}出多张试卷（同一范围出多张不同题目）`}>
            <input type="checkbox" checked={multiActive} disabled={busy || (!multiActive && !canMulti)} onChange={toggleMulti} />
            <span className="pl-opt-multi-text">{g.title}出多张试卷</span>
          </label>
          {multiActive && <div className="pl-stepper">
            <button type="button" className="pl-step-btn" aria-label={`减少 ${g.title} 张数`}
              disabled={busy || g.paper_count <= 2} onClick={() => setMultiCount(g.paper_count - 1)}>−</button>
            <input className="pl-step-input" type="number" aria-label={`${g.title} 张数`} min={2} max={maxForGroup}
              disabled={busy} value={g.paper_count} onChange={e => setMultiCount(Number(e.target.value))} />
            <button type="button" className="pl-step-btn" aria-label={`增加 ${g.title} 张数`}
              disabled={busy || g.paper_count >= maxForGroup} onClick={() => setMultiCount(g.paper_count + 1)}>+</button>
          </div>}
          {!unitActive && !multiActive && <span className="pl-opt-hint">默认出 1 张</span>}
        </div>
      </article>;
    })}

    <button type="button" className="pl-add-more" disabled={busy || remainingPapers <= 0} onClick={onAdd}>
      <Plus size={16} strokeWidth={2} aria-hidden="true" />
      <span>{remainingPapers > 0 ? '继续添加试卷' : '已达单次张数上限'}</span>
    </button>
  </div>;
}
