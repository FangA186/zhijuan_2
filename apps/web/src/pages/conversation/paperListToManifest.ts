import type { BatchMode, BatchRowDraft } from '../../types/batchManifest';
import type { PaperListGroup } from '../../types/paperList';

function variantCode(index: number): string {
  return index < 26 ? String.fromCharCode(65 + index) : `V${index + 1}`;
}

export function paperListToManifest(groups: PaperListGroup[]): { mode: BatchMode; rows: BatchRowDraft[] } {
  const rows: BatchRowDraft[] = [];
  for (const group of groups) {
    const scopeText = group.unit_summaries.map(u => u.title).join('、') || group.reference_file?.name || '已选范围';
    const baseOverrides: Record<string, unknown> = {
      ...(group.prompt_text.trim() ? { row_requirements: group.prompt_text.trim() } : {}),
      ...(group.group_settings || {}),
    };
    if (group.mode === 'parallel') {
      const count = Math.max(2, group.paper_count);
      for (let i = 0; i < count; i += 1) {
        rows.push({
          row_id: null,
          group_id: group.group_id,
          group_mode: 'parallel',
          title: `${group.title} 第 ${i + 1} 卷`,
          variant_label: variantCode(i),
          scope_node_ids: [...group.unit_node_ids],
          scope_summary: scopeText,
          curriculum_selection: group.curriculum_selection,
          reference_file: group.reference_file,
          overrides: group.prompt_text.trim() ? { row_requirements: group.prompt_text.trim() } : {},
          validation_issues: [],
        });
      }
    } else if (group.mode === 'unit_series') {
      const units = group.unit_summaries.length
        ? group.unit_summaries
        : group.unit_node_ids.map(id => ({ node_id: id, title: id }));
      for (const u of units) {
        rows.push({
          row_id: null,
          group_id: group.group_id,
          group_mode: 'unit_series',
          title: `${u.title}练习卷`,
          variant_label: null,
          scope_node_ids: [u.node_id],
          scope_summary: u.title,
          curriculum_selection: group.curriculum_selection,
          reference_file: group.reference_file,
          overrides: { ...baseOverrides },
          validation_issues: [],
        });
      }
    } else {
      rows.push({
        row_id: null,
        group_id: group.group_id,
        group_mode: 'single',
        title: group.title,
        variant_label: null,
        scope_node_ids: [...group.unit_node_ids],
        scope_summary: scopeText,
        curriculum_selection: group.curriculum_selection,
        reference_file: group.reference_file,
        overrides: { ...baseOverrides },
        validation_issues: [],
      });
    }
  }
  let mode: BatchMode = 'mixed_groups';
  if (groups.length === 1) {
    if (groups[0].mode === 'parallel') mode = 'parallel_ab';
    else if (groups[0].mode === 'unit_series' && rows.length >= 2) mode = 'unit_series';
  }
  return { mode, rows };
}

export function paperListDiffersFromManifest(
  groups: PaperListGroup[],
  manifestRows: BatchRowDraft[],
): boolean {
  const converted = paperListToManifest(groups);
  if (manifestRows.length !== converted.rows.length) return true;
  if (!manifestRows.some(r => r.group_id)) return false;
  const srv = manifestRows.map(r => `${r.group_id || ''}:${r.scope_node_ids.join(',')}`).join('|');
  const cur = converted.rows.map(r => `${r.group_id || ''}:${r.scope_node_ids.join(',')}`).join('|');
  return srv !== cur;
}
