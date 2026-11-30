import type { BatchRowDraft } from '../../types/batchManifest';
import type { CurriculumSelection } from '../../types/curriculumSelection';
import { flattenPrimaryUnits, type PrimaryUnitItem } from './batchDraftHelpers';

export function BatchUnitSelector({ selection, rows, disabled, onToggle }: {
  selection?: CurriculumSelection | null;
  rows: BatchRowDraft[];
  disabled: boolean;
  onToggle: (unit: PrimaryUnitItem, checked: boolean) => void;
}) {
  const units = flattenPrimaryUnits(selection);
  if (!units.length) {
    return <p className="batch-muted">请先在「教材与要求」步骤勾选教材目录单元。</p>;
  }
  const isChecked = (unit: PrimaryUnitItem) => {
    const key = unit.scope_node_ids.join(',');
    return rows.some(r => r.scope_node_ids.join(',') === key || r.scope_node_ids.includes(unit.node_id));
  };
  return <div className="batch-unit-picker">
    <span className="batch-unit-label">勾选出卷单元（按教材顺序）</span>
    <div className="batch-unit-checks">
      {units.map(unit => <label key={unit.node_id} className="batch-unit-chip">
        <input type="checkbox" disabled={disabled} checked={isChecked(unit)}
          onChange={e => onToggle(unit, e.target.checked)} />
        <span>{unit.title}</span>
      </label>)}
    </div>
  </div>;
}
