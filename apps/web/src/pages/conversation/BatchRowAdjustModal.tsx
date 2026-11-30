import { useState } from 'react';
import type { BatchMode, BatchRowDraft } from '../../types/batchManifest';
import type { CurriculumSelection } from '../../types/curriculumSelection';
import { WorkbenchSelect } from '../../components/WorkbenchSelect';
import { flattenPrimaryUnits } from './batchDraftHelpers';

const DIFF_OPTIONS = [
  ['easy', '基础偏易'], ['medium', '均衡适中'], ['hard', '中等偏难'],
  ['competition', '拔高竞赛'], ['custom', '自定义比例'],
] as const;

const PURPOSE_OPTIONS = [
  ['diagnosis', '诊断'], ['formal', '正式考试'], ['practice', '练习'], ['review', '复习'],
] as const;

export function BatchRowAdjustModal({ mode, row, commonValues, selection, disabled, onApply, onClose }: {
  mode: BatchMode; row: BatchRowDraft; commonValues: Record<string, unknown>;
  selection?: CurriculumSelection | null; disabled: boolean;
  onApply: (patch: Partial<BatchRowDraft>) => void; onClose: () => void;
}) {
  const units = flattenPrimaryUnits(row.curriculum_selection || selection);
  const [title, setTitle] = useState(row.title);
  const [variant, setVariant] = useState(row.variant_label || '');
  const [scopeIds, setScopeIds] = useState<string[]>(() => (
    row.scope_node_ids.length ? row.scope_node_ids : units.flatMap(u => u.scope_node_ids)
  ));
  const [scopeSummary, setScopeSummary] = useState(row.scope_summary);
  const [overrides, setOverrides] = useState<Record<string, unknown>>({ ...row.overrides });
  const isStrictParallel = mode === 'parallel_ab' && !row.group_id;
  const showVariant = mode === 'parallel_ab' || row.group_mode === 'parallel';
  const showUnitPicker = !isStrictParallel && units.length > 0;

  const dropOverride = (...keys: string[]) => setOverrides(prev => {
    const next = { ...prev };
    keys.forEach(k => delete next[k]);
    return next;
  });

  const toggleScope = (ids: string[], summaryTitle: string, checked: boolean) => {
    const next = checked ? Array.from(new Set([...scopeIds, ...ids])) : scopeIds.filter(id => !ids.includes(id));
    setScopeIds(next);
    const chosen = units.filter(u => u.scope_node_ids.every(id => next.includes(id))).map(u => u.title);
    setScopeSummary(chosen.join('、') || (checked ? summaryTitle : ''));
  };

  const diffLevel = typeof overrides.difficulty_level === 'string' ? overrides.difficulty_level : '';
  const diffDist = (overrides.difficulty_distribution as Record<string, number> | undefined) || { basic: 50, medium: 30, advanced: 20 };

  return <div className="batch-modal-backdrop" role="presentation" onClick={onClose}>
    <div className="batch-modal" role="dialog" aria-modal="true" aria-label={`调整 ${row.title}`} onClick={e => e.stopPropagation()}>
      <header className="batch-modal-head"><h3>调整单卷设置</h3><button type="button" onClick={onClose} aria-label="关闭">×</button></header>
      <div className="batch-modal-body">
        <label>卷名<input aria-label="单卷名称" maxLength={100} disabled={disabled} value={title} onChange={e => setTitle(e.target.value)} /></label>
        {showVariant && <label>卷别<input aria-label="卷别" maxLength={16} disabled={disabled} value={variant} onChange={e => setVariant(e.target.value)} /></label>}
        {showUnitPicker && <fieldset className="batch-modal-scope"><legend>本卷教材范围</legend>
          {units.map(u => {
            const active = u.scope_node_ids.every(id => scopeIds.includes(id));
            return <label key={u.node_id} className={`batch-unit-row${active ? ' is-checked' : ''}`}>
              <input type="checkbox" disabled={disabled} checked={active} onChange={e => toggleScope(u.scope_node_ids, u.title, e.target.checked)} />
              <span>{u.title}</span>
            </label>;
          })}
        </fieldset>}
        <div className="batch-override-row">
          <label>单卷要求<textarea aria-label="单卷要求" rows={2} maxLength={1000} disabled={disabled} placeholder="继承公共设置"
            value={String(overrides.row_requirements ?? '')}
            onChange={e => e.target.value ? setOverrides({ ...overrides, row_requirements: e.target.value }) : dropOverride('row_requirements')} /></label>
          {'row_requirements' in overrides && <button type="button" disabled={disabled} onClick={() => dropOverride('row_requirements')}>恢复继承</button>}
        </div>
        {!isStrictParallel && <>
          <div className="batch-override-row">
            <label>总分（分）<input aria-label="单卷总分" type="number" min="1" disabled={disabled}
              placeholder={commonValues.target_total_score_x100 ? `继承 ${Number(commonValues.target_total_score_x100) / 100}` : '继承公共设置'}
              value={typeof overrides.target_total_score_x100 === 'number' ? String(overrides.target_total_score_x100 / 100) : ''}
              onChange={e => e.target.value ? setOverrides({ ...overrides, target_total_score_x100: Math.round(Number(e.target.value) * 100) }) : dropOverride('target_total_score_x100')} /></label>
            {'target_total_score_x100' in overrides && <button type="button" disabled={disabled} onClick={() => dropOverride('target_total_score_x100')}>恢复继承</button>}
          </div>
          <div className="batch-override-row">
            <label>难度<WorkbenchSelect ariaLabel="单卷难度" disabled={disabled} value={diffLevel}
              options={[{ value: '', label: '继承公共设置' }, ...DIFF_OPTIONS.map(([k, label]) => ({ value: k, label }))]}
              onChange={v => {
                if (!v) dropOverride('difficulty_level', 'difficulty_distribution');
                else if (v === 'custom') setOverrides({ ...overrides, difficulty_level: 'custom', difficulty_distribution: diffDist });
                else { const next: Record<string, unknown> = { ...overrides, difficulty_level: v }; delete next.difficulty_distribution; setOverrides(next); }
              }} /></label>
            {'difficulty_level' in overrides && <button type="button" disabled={disabled} onClick={() => dropOverride('difficulty_level', 'difficulty_distribution')}>恢复继承</button>}
          </div>
          {diffLevel === 'custom' && <div className="batch-custom-diff">
            {(['basic', 'medium', 'advanced'] as const).map(tier => <label key={tier}>
              {tier === 'basic' ? '基础%' : tier === 'medium' ? '中档%' : '困难%'}
              <input type="number" min="0" max="100" disabled={disabled} value={diffDist[tier] ?? 0}
                onChange={e => setOverrides({ ...overrides, difficulty_distribution: { ...diffDist, [tier]: Number(e.target.value) } })} />
            </label>)}
          </div>}
          <div className="batch-override-row">
            <label>时长（分钟）<input aria-label="单卷时长" type="number" min="1" max="1440" disabled={disabled}
              placeholder={commonValues.duration_minutes ? `继承 ${commonValues.duration_minutes}` : '继承公共设置'}
              value={typeof overrides.duration_minutes === 'number' ? String(overrides.duration_minutes) : ''}
              onChange={e => e.target.value ? setOverrides({ ...overrides, duration_minutes: Number(e.target.value) }) : dropOverride('duration_minutes')} /></label>
            {'duration_minutes' in overrides && <button type="button" disabled={disabled} onClick={() => dropOverride('duration_minutes')}>恢复继承</button>}
          </div>
          <div className="batch-override-row">
            <label>用途<WorkbenchSelect ariaLabel="单卷用途" disabled={disabled} value={String(overrides.purpose ?? '')}
              options={[{ value: '', label: '继承公共设置' }, ...PURPOSE_OPTIONS.map(([k, label]) => ({ value: k, label }))]}
              onChange={v => v ? setOverrides({ ...overrides, purpose: v }) : dropOverride('purpose')} /></label>
            {'purpose' in overrides && <button type="button" disabled={disabled} onClick={() => dropOverride('purpose')}>恢复继承</button>}
          </div>
        </>}
      </div>
      <footer className="batch-modal-foot">
        <button type="button" onClick={onClose}>取消</button>
        <button type="button" className="six-primary" disabled={disabled || !title.trim()}
          onClick={() => { onApply({ title: title.trim(), variant_label: variant.trim() || null, scope_node_ids: scopeIds, scope_summary: scopeSummary, overrides }); onClose(); }}>确认调整</button>
      </footer>
    </div>
  </div>;
}
