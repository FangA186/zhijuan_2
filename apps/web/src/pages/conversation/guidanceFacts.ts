import { difficultyForm } from './difficultyLevels';
import type { WorkbenchGuidance } from '../../types/conversation';

export const grades = ['一年级', '二年级', '三年级', '四年级', '五年级', '六年级', '七年级', '八年级', '九年级', '高一', '高二', '高三'];
export function guidanceFacts(guidance?: WorkbenchGuidance | null, material?: { values?: Record<string, unknown> } | null, saved?: Record<string,unknown>, frozen?: Record<string, unknown>, savedRegionLabel?: string) {
  const known = guidance?.known_values || {};
  const understood = material?.values || {};
  const value = (key: string) => saved && Object.prototype.hasOwnProperty.call(saved,key) ? saved[key] : material ? understood[key] : known[key];
  const region = value('region');
  const regionLabel = typeof region === 'object' && region !== null ? (savedRegionLabel || known.region_label) : region;
  const summary = material ? undefined : guidance?.template_summary;
  const sourceTitle = summary?.title || '';
  const level = value('difficulty_level') ?? frozen?.difficulty_level ?? (!material && (saved || frozen) ? 'medium' : '');
  const distribution = value('difficulty_distribution') ?? frozen?.difficulty_distribution;
  const scope = (material ? understood.taught_scope : known.taught_scope) as { topics?: string[] } | undefined;
  return {
    title: String(value('title') ?? sourceTitle ?? ''),
    // Subject, grade, term and textbook come only from the teacher's textbook
    // choice; the program must not prefill them from the title or file name.
    subject_label: '', grade_label: '', textbook: '', module: '',
    region: String(regionLabel ?? ''),
    scope: ((value('taught_scope') as { topics?: string[] } | undefined)?.topics || scope?.topics || []).join('、'),
    duration_minutes: !material && guidance?.duration_sources?.conflict ? '' : String(value('duration_minutes') ?? summary?.duration_minutes ?? ''),
    duration_sources_hash: '',
    total_score: value(material ? 'target_total_score_x100' : 'total_score_x100') != null ? String(Number(value(material ? 'target_total_score_x100' : 'total_score_x100')) / 100) : summary?.total_score_x100 != null ? String(summary.total_score_x100 / 100) : '',
    purpose: String(value('purpose') ?? ''),
    ...difficultyForm(level, distribution),
  };
}
export type GuidanceFields = ReturnType<typeof guidanceFacts>;
