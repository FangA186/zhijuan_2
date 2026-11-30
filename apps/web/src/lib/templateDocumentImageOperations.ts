import type { TemplateDocument, TemplateQuestion } from '../types/templateDocument';

export interface QuestionImageTarget { id: string; label: string }

export function questionImageTargets(document: TemplateDocument): QuestionImageTarget[] {
  const result: QuestionImageTarget[] = [];
  const visit = (sectionTitle: string, question: TemplateQuestion, parents: string[], index: number) => {
    const label = question.number_label || `第${index + 1}题`;
    const path = [...parents, label];
    result.push({ id: question.id, label: `${sectionTitle} · ${path.join(' ')}` });
    question.children.forEach((child, childIndex) => visit(sectionTitle, child, path, childIndex));
  };
  document.sections.forEach(section => section.questions.forEach((question, index) => visit(section.title, question, [], index)));
  return result;
}

export function movePublicImageToQuestion(document: TemplateDocument, blockId: string, targetId: string): TemplateDocument {
  if (!questionImageTargets(document).some(item => item.id === targetId)) return document;
  const moved: { block: TemplateQuestion['blocks'][number] | null; sourceQuestionId: string | null } = {
    block: null, sourceQuestionId: null,
  };
  const take = (blocks: TemplateQuestion['blocks'], questionId: string) => blocks.filter(block => {
    if (moved.block || block.id !== blockId || block.type !== 'image' || !block.asset_id) return true;
    moved.block = block; moved.sourceQuestionId = questionId; return false;
  });
  const remove = (question: TemplateQuestion): TemplateQuestion => ({
    ...question, blocks: take(question.blocks, question.id),
    options: question.options.map(option => ({ ...option, blocks: take(option.blocks, question.id) })),
    children: question.children.map(remove),
  });
  const sections = document.sections.map(section => ({ ...section, questions: section.questions.map(remove) }));
  const block = moved.block;
  if (!block || moved.sourceQuestionId === targetId) return document;
  const ids: string[] = block.source_ids || [];
  const handling = new Map(document.source_handling.map(item => [item.source_id, item]));
  if (ids.some(id => handling.get(id)?.disposition !== 'document')) return document;
  const append = (question: TemplateQuestion): TemplateQuestion => question.id === targetId
    ? { ...question, blocks: [...question.blocks, block] }
    : { ...question, children: question.children.map(append) };
  return { ...document, sections: sections.map(section => ({ ...section, questions: section.questions.map(append) })),
    source_handling: document.source_handling.map(item => ids.includes(item.source_id) ? { ...item, node_id: targetId } : item) };
}

export function movePublicImageWithinQuestion(document: TemplateDocument, blockId: string, offset: -1 | 1): TemplateDocument {
  let moved = false;
  const reorder = (blocks: TemplateQuestion['blocks']): TemplateQuestion['blocks'] => {
    const from = blocks.findIndex(block => block.id === blockId && block.type === 'image' && !!block.asset_id);
    if (from < 0) return blocks;
    const ids = blocks[from].source_ids || [];
    const handling = new Map(document.source_handling.map(item => [item.source_id, item]));
    if (ids.some(id => handling.get(id)?.disposition !== 'document')) return blocks;
    const to = from + offset;
    if (to < 0 || to >= blocks.length) return blocks;
    const result = [...blocks]; [result[from], result[to]] = [result[to], result[from]]; moved = true;
    return result;
  };
  const reorderQuestion = (question: TemplateQuestion): TemplateQuestion => ({
    ...question, blocks: reorder(question.blocks),
    options: question.options.map(option => ({ ...option, blocks: reorder(option.blocks) })),
    children: question.children.map(reorderQuestion),
  });
  const sections = document.sections.map(section => ({ ...section, questions: section.questions.map(reorderQuestion) }));
  return moved ? { ...document, sections } : document;
}
