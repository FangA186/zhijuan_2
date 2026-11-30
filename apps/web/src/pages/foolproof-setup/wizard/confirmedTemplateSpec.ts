import type { ExamSpec } from '../../../types/spec';
import type { ConfirmedTemplateRef, TemplateRecord } from '../../../types/regionalTemplate';
import { alignConcreteSections } from '../../../lib/topicPlanning.ts';

export function sameTemplateCurriculum(spec: ExamSpec, template: Pick<TemplateRecord, 'curriculum' | 'purpose'>): boolean {
  const value = template.curriculum;
  return spec.material_id === value.textbook_id && (spec.subject_label || spec.subject_code) === value.subject &&
    spec.grade_label === value.grade && spec.module === value.volume && spec.purpose === template.purpose;
}

export function confirmedTemplateSpec(spec: ExamSpec, template: TemplateRecord, selection: ConfirmedTemplateRef): ExamSpec {
  const sections = template.structure.sections.map(section => ({
    id: section.id, title: section.title, question_type: section.question_type, count: section.count,
    item_scores_x100: [...(section.item_scores_x100 || [])], score_each_x100: section.item_scores_x100?.[0] || 0,
    total_score_x100: (section.item_scores_x100 || []).reduce((sum, value) => sum + value, 0),
    topics: spec.sections.find(previous => previous.id === section.id)?.topics || [],
  }));
  return { ...spec, region: selection.target_region,
    confirmed_template: {
      source_kind: template.source_kind,
      template_id: selection.template_id, template_version: selection.template_version,
      structure_version: selection.structure_version, confirmation_id: selection.confirmation_id,
      target_region: selection.target_region,
      acknowledge_region_difference: selection.acknowledge_region_difference,
      source_completeness_acknowledged: selection.source_completeness_acknowledged,
    },
    sections: alignConcreteSections(sections, spec.taught_scope.topics),
    total_score_x100: template.structure.total_score_x100 || 0,
    duration_minutes: template.structure.duration_minutes ?? spec.duration_minutes,
  };
}
