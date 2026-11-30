import { concreteTopics, alignConcreteSections } from '../../lib/topicPlanning';
import { markTopicSources } from '../../lib/sectionScope';
import type { ExamSpec } from '../../types/spec';
import type { FoolproofTemplate } from './FoolproofSetupModel';

export function applyFoolproofTemplate(spec: ExamSpec, template: FoolproofTemplate, context: string): ExamSpec {
  const topics = concreteTopics(Array.from(new Set(template.sections.flatMap(section => section.topics || []))));
  markTopicSources(context, topics, 'template');
  const merged = Array.from(new Set([...concreteTopics(spec.taught_scope?.topics || []), ...topics]));
  return { ...spec, title: template.title || spec.title, total_score_x100: template.total_score_x100,
    duration_minutes: template.duration_minutes, sections: alignConcreteSections(template.sections, merged),
    taught_scope: { ...spec.taught_scope, topics: merged, scope_confirmed: false } };
}
