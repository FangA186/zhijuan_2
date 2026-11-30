import type { TemplateBlock, TemplateDocument, TemplateMaterial, TemplateQuestion } from '../types/templateDocument';
import { publicQuestionSources, publicSectionSources, questionNodeIds, reconcileSourcesAfterDeletion, sectionNodeIds } from './templateDocumentSourceHandling.ts';

export function updateBlock(document: TemplateDocument, blockId: string, update: Partial<TemplateBlock>): TemplateDocument {
  const blocks = (items: TemplateBlock[]) => items.map(block => block.id === blockId ? { ...block, ...update } : block);
  return { ...document, document: { ...document.document, blocks: blocks(document.document.blocks) }, sections: document.sections.map(section => ({
    ...section, blocks: blocks(section.blocks),
    materials: section.materials.map(material => ({ ...material, blocks: blocks(material.blocks) })),
    questions: section.questions.map(question => updateQuestionBlocks(question, blocks)),
  })) };
}

function updateQuestionBlocks(question: TemplateQuestion, blocks: (items: TemplateBlock[]) => TemplateBlock[]): TemplateQuestion {
  return { ...question, blocks: blocks(question.blocks), options: question.options.map(option => ({ ...option, blocks: blocks(option.blocks) })), children: question.children.map(child => updateQuestionBlocks(child, blocks)) };
}

export function moveQuestion(document: TemplateDocument, questionId: string, targetSectionId: string): TemplateDocument {
  if (!document.sections.some(section => section.id === targetSectionId)) return document;
  let moving: TemplateQuestion | undefined;
  let sourceSectionId = '';
  const contains = (question: TemplateQuestion): boolean => question.id === questionId || question.children.some(contains);
  sourceSectionId = document.sections.find(section => section.questions.some(contains))?.id || '';
  if (sourceSectionId === targetSectionId) return document;
  const remove = (question: TemplateQuestion): TemplateQuestion | null => {
    if (question.id === questionId) { moving = question; return null; }
    return { ...question, children: question.children.map(remove).filter((item): item is TemplateQuestion => item !== null) };
  };
  const sections = document.sections.map(section => ({ ...section, questions: section.questions.map(remove).filter((item): item is TemplateQuestion => item !== null) }));
  if (!moving) return document;
  const usedMaterials = new Set<string>();
  const collect = (items: TemplateQuestion[]) => items.forEach(item => { item.material_ids.forEach(id => usedMaterials.add(id)); collect(item.children); });
  collect([moving]);
  const source = document.sections.find(section => section.id === sourceSectionId);
  const copies = (source?.materials || []).filter(item => usedMaterials.has(item.id)).map(item => ({
    ...item, id: crypto.randomUUID(), blocks: item.blocks.map(block => ({ ...block, id: crypto.randomUUID() })),
  }));
  const ids = new Map((source?.materials || []).filter(item => usedMaterials.has(item.id)).map((item, index) => [item.id, copies[index].id]));
  const remap = (question: TemplateQuestion): TemplateQuestion => ({ ...question, material_ids: question.material_ids.map(id => ids.get(id) || id), children: question.children.map(remap) });
  const moved = remap(moving);
  return renumberDocument({ ...document, sections: sections.map(section => section.id === targetSectionId ? { ...section, materials: [...section.materials, ...copies], questions: [...section.questions, moved] } : section) });
}

export function moveQuestionOrder(document: TemplateDocument, questionId: string, offset: number): TemplateDocument {
  const move = (items: TemplateQuestion[]): { items: TemplateQuestion[]; found: boolean } => {
    const index = items.findIndex(item => item.id === questionId);
    if (index >= 0) {
      const target = index + offset; if (target < 0 || target >= items.length) return { items, found: true };
      const next = [...items]; [next[index], next[target]] = [next[target], next[index]]; return { items: next, found: true };
    }
    for (let i = 0; i < items.length; i++) {
      const result = move(items[i].children);
      if (result.found) return { items: items.map((item, j) => j === i ? { ...item, children: result.items } : item), found: true };
    }
    return { items, found: false };
  };
  let moved = false;
  const sections = document.sections.map(section => { const result = move(section.questions); moved ||= result.found; return { ...section, questions: result.items }; });
  return moved ? renumberDocument({ ...document, sections }) : document;
}

export function questionTotals(document: TemplateDocument) {
  const all = document.sections.flatMap(section => section.questions.flatMap(flattenQuestions));
  const questions = all.filter(item => !item.children.length);
  return { count: questions.length, score_x100: questions.reduce((sum, item) => item.score_x100 == null ? sum : sum + item.score_x100, 0), unknownScores: questions.filter(item => item.score_x100 == null).length };
}

export function scoreAudit(document: TemplateDocument) {
  const sections = document.sections.map(section => {
    const questions = section.questions.flatMap(flattenQuestions).filter(item => !item.children.length);
    const known = questions.filter(item => item.score_x100 != null).reduce((sum, item) => sum + item.score_x100!, 0);
    return { id: section.id, score_x100: section.score_x100, question_score_x100: known, unknown: questions.filter(item => item.score_x100 == null).length };
  });
  const questionScore = sections.reduce((sum, section) => sum + section.question_score_x100, 0);
  const total = document.document.total_score_x100;
  return { sections, questionScore, total, unknownQuestions: sections.reduce((sum, section) => sum + section.unknown, 0), unknownSections: sections.filter(section => section.score_x100 == null).length,
    matches: total != null && sections.every(section => section.unknown === 0 && section.score_x100 === section.question_score_x100) && sections.every(section => section.score_x100 != null) && sections.reduce((sum, section) => sum + (section.score_x100 || 0), 0) === total && questionScore === total };
}

function flattenQuestions(question: TemplateQuestion): TemplateQuestion[] { return [question, ...question.children.flatMap(flattenQuestions)]; }

export function addSection(document: TemplateDocument): TemplateDocument {
  return { ...document, sections: [...document.sections, { id: crypto.randomUUID(), title: '新大题', score_x100: null, blocks: [], materials: [], questions: [] }] };
}

export function moveSection(document: TemplateDocument, sectionId: string, offset: number): TemplateDocument {
  const from = document.sections.findIndex(section => section.id === sectionId); const to = from + offset;
  if (from < 0 || to < 0 || to >= document.sections.length) return document;
  const sections = [...document.sections]; const [section] = sections.splice(from, 1); sections.splice(to, 0, section);
  return renumberDocument({ ...document, sections });
}

export function deleteSection(document: TemplateDocument, sectionId: string): TemplateDocument {
  const removed = document.sections.find(section => section.id === sectionId);
  if (!removed) return document;
  const next = { ...document, sections: document.sections.filter(section => section.id !== sectionId) };
  const reconciled = reconcileSourcesAfterDeletion(next, publicSectionSources(removed), sectionNodeIds(removed));
  return renumberDocument(reconciled);
}

export function addQuestion(document: TemplateDocument, sectionId: string): TemplateDocument {
  const question: TemplateQuestion = { id: crypto.randomUUID(), number_label: '', kind: null, score_x100: null, blocks: [{ id: crypto.randomUUID(), type: 'text', origin: 'teacher', text: '', source_anchor: null, source_ids: [] }], material_ids: [], children: [], options: [] };
  return renumberDocument({ ...document, sections: document.sections.map(section => section.id === sectionId ? { ...section, questions: [...section.questions, question] } : section) });
}

export function deleteQuestion(document: TemplateDocument, questionId: string): TemplateDocument {
  const contains = (item: TemplateQuestion): TemplateQuestion | null => item.id === questionId ? item :
    item.children.map(contains).find((match): match is TemplateQuestion => match !== null) || null;
  const removed = document.sections.flatMap(section => section.questions).map(contains)
    .find((match): match is TemplateQuestion => match !== null);
  if (!removed) return document;
  const remove = (items: TemplateQuestion[]): TemplateQuestion[] => items.filter(item => item.id !== questionId).map(item => ({ ...item, children: remove(item.children) }));
  const next = { ...document, sections: document.sections.map(section => ({ ...section, questions: remove(section.questions) })) };
  const reconciled = reconcileSourcesAfterDeletion(next, publicQuestionSources(removed), questionNodeIds(removed));
  return renumberDocument(reconciled);
}

export function updateQuestion(document: TemplateDocument, questionId: string, patch: Partial<TemplateQuestion>): TemplateDocument {
  const update = (items: TemplateQuestion[]): TemplateQuestion[] => items.map(item => item.id === questionId
    ? { ...item, ...patch }
    : { ...item, children: update(item.children) });
  return { ...document, sections: document.sections.map(section => ({ ...section, questions: update(section.questions) })) };
}

export function updateSection(document: TemplateDocument, sectionId: string, patch: Partial<TemplateDocument['sections'][number]>): TemplateDocument {
  return { ...document, sections: document.sections.map(section => section.id === sectionId ? { ...section, ...patch } : section) };
}

export function canMergeQuestions(document: TemplateDocument, sectionId: string, ids: string[]): boolean {
  if (ids.length < 2 || new Set(ids).size !== ids.length) return false;
  const section = document.sections.find(item => item.id === sectionId);
  const indexes = section?.questions.flatMap((question, index) => ids.includes(question.id) ? [index] : []) || [];
  return Boolean(section && indexes.length === ids.length && indexes.at(-1)! - indexes[0] === indexes.length - 1);
}

export function mergeQuestions(document: TemplateDocument, sectionId: string, ids: string[]): TemplateDocument {
  if (!canMergeQuestions(document, sectionId, ids)) return document;
  const section = document.sections.find(item => item.id === sectionId)!;
  const indexes = section.questions.flatMap((question, index) => ids.includes(question.id) ? [index] : []);
  const first = indexes[0];
  const children = section.questions.slice(first, first + ids.length);
  const parent: TemplateQuestion = { id: crypto.randomUUID(), number_label: '', kind: 'material_group', score_x100: null, blocks: [], material_ids: [], children, options: [] };
  const questions = [...section.questions.slice(0, first), parent, ...section.questions.slice(first + ids.length)];
  return renumberDocument({ ...document, sections: document.sections.map(item => item.id === sectionId ? { ...item, questions } : item) });
}

export function canSplitQuestion(document: TemplateDocument, questionId: string): boolean {
  const group = document.sections.flatMap(section => section.questions.flatMap(flattenQuestions)).find(item => item.id === questionId);
  if (!group?.children.length || group.options.length) return false;
  if (group.score_x100 == null) return true;
  const leaves = group.children.flatMap(flattenQuestions).filter(item => !item.children.length);
  return leaves.every(item => item.score_x100 != null) && leaves.reduce((sum, item) => sum + item.score_x100!, 0) === group.score_x100;
}

export function splitQuestion(document: TemplateDocument, questionId: string): TemplateDocument {
  if (!canSplitQuestion(document, questionId)) return document;
  const contains = (question: TemplateQuestion): boolean => question.id === questionId || question.children.some(contains);
  const sectionId = document.sections.find(section => section.questions.some(contains))?.id;
  let sharedMaterial: TemplateMaterial | null = null;
  const split = (items: TemplateQuestion[]): TemplateQuestion[] => items.flatMap(item => {
    if (item.id !== questionId) return [{ ...item, children: split(item.children) }];
    const inherited = [...item.material_ids];
    if (item.blocks.length) {
      sharedMaterial = { id: crypto.randomUUID(), blocks: item.blocks };
      inherited.push(sharedMaterial.id);
    }
    const materialIds = [...new Set(inherited)];
    return item.children.map(child => ({ ...child, material_ids: [...new Set([...materialIds, ...child.material_ids])] }));
  });
  let sections = document.sections.map(section => ({ ...section, questions: split(section.questions) }));
  const promoted = sharedMaterial as TemplateMaterial | null;
  if (promoted) sections = sections.map(section => section.id === sectionId ? { ...section, materials: [...section.materials, promoted] } : section);
  const promotedSources = new Set(promoted?.blocks.flatMap(block => block.source_ids || []) || []);
  const source_handling = (document.source_handling || []).map(item => promotedSources.has(item.source_id)
    ? { ...item, node_id: promoted!.id } : item);
  return renumberDocument({ ...document, sections, source_handling });
}

function renumberDocument(document: TemplateDocument): TemplateDocument {
  let topLevel = 1;
  const children = (items: TemplateQuestion[], parents: string[] = []): TemplateQuestion[] => items.map((item, index) => {
    const path = [...parents, `(${index + 1})`];
    return { ...item, number_label: path.join(''), children: children(item.children, path) };
  });
  return { ...document, sections: document.sections.map(section => ({ ...section, questions: section.questions.map(item => {
    const number_label = `${topLevel++}.`;
    return { ...item, number_label, children: children(item.children) };
  }) })) };
}
