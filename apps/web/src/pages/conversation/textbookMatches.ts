import type { TextbookSummary } from '../../types/spec';
import type { GuidanceFields } from './guidanceFacts';

export const textbookKey = (values: GuidanceFields) => JSON.stringify([values.subject_label, values.grade_label, values.module]);
export function matchingTextbooks(items: TextbookSummary[], values: GuidanceFields) {
  return items.filter(item => item.isVisible !== false
    && item.dims?.zxxxk?.name === values.subject_label && item.dims?.zxxnj?.name === values.grade_label
    && (!values.module || item.dims?.zxxcc?.name === values.module));
}
