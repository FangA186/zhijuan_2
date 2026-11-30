import type { TemplateDocument, TemplateQuestion, TemplateSection } from '../types/templateDocument';

type SourceRow = TemplateDocument['source_handling'][number];
type References = Map<string, string[]>;

function sourceIds(blocks: TemplateDocument['document']['blocks']): string[] {
  return blocks.filter(block => block.type !== 'source' && hasContent(block))
    .flatMap(block => block.source_ids || []);
}

function hasContent(block: TemplateDocument['document']['blocks'][number]): boolean {
  return Boolean(block.text?.trim() || block.asset_id ||
    block.rows?.some(row => row.some(cell => cell.trim())));
}

function addReferences(references: References, blocks: TemplateDocument['document']['blocks'], nodeId: string): void {
  for (const id of sourceIds(blocks)) {
    const nodes = references.get(id) || [];
    if (!nodes.includes(nodeId)) references.set(id, [...nodes, nodeId]);
  }
}

function addQuestionReferences(references: References, item: TemplateQuestion): void {
  addReferences(references, item.blocks, item.id);
  item.options.forEach(option => addReferences(references, option.blocks, item.id));
  item.children.forEach(child => addQuestionReferences(references, child));
}

function documentReferences(document: TemplateDocument): References {
  const found: References = new Map();
  addReferences(found, document.document.blocks, document.document.id);
  for (const section of document.sections) {
    addReferences(found, section.blocks, section.id);
    section.materials.forEach(material => addReferences(found, material.blocks, material.id));
    section.questions.forEach(question => addQuestionReferences(found, question));
  }
  return found;
}

export function publicQuestionSources(question: TemplateQuestion): Set<string> {
  const found = new Set<string>();
  const collect = (item: TemplateQuestion) => {
    sourceIds(item.blocks).forEach(id => found.add(id));
    item.options.forEach(option => sourceIds(option.blocks).forEach(id => found.add(id)));
    item.children.forEach(collect);
  };
  collect(question);
  return found;
}

export function publicSectionSources(section: TemplateSection): Set<string> {
  const found = new Set(sourceIds(section.blocks));
  section.materials.forEach(item => sourceIds(item.blocks).forEach(id => found.add(id)));
  section.questions.forEach(question => publicQuestionSources(question).forEach(id => found.add(id)));
  return found;
}

export function questionNodeIds(question: TemplateQuestion): Set<string> {
  const found = new Set<string>([question.id]);
  question.children.forEach(child => questionNodeIds(child).forEach(id => found.add(id)));
  return found;
}

export function sectionNodeIds(section: TemplateSection): Set<string> {
  const found = new Set<string>([section.id, ...section.materials.map(item => item.id)]);
  section.questions.forEach(question => questionNodeIds(question).forEach(id => found.add(id)));
  return found;
}

export function reconcileSourcesAfterDeletion(document: TemplateDocument, removedSources: Set<string>, removedNodes: Set<string>): TemplateDocument {
  const references = documentReferences(document);
  const excluded = new Set<string>();
  const source_handling: SourceRow[] = document.source_handling.map(row => {
    const nodes = references.get(row.source_id) || [];
    if (row.disposition === 'answer') return row.node_id && removedNodes.has(row.node_id) ? { ...row, node_id: null } : row;
    if (row.disposition === 'excluded') return row;
    if (row.disposition === 'document' && removedSources.has(row.source_id) && !nodes.length) {
      excluded.add(row.source_id);
      return { ...row, disposition: 'excluded', node_id: null,
        reason: '教师删除唯一引用该原文的内容并确认排除', teacher_acknowledged: true };
    }
    if (row.disposition === 'document' && nodes.length && (!row.node_id || !nodes.includes(row.node_id))) {
      return { ...row, node_id: nodes[0] };
    }
    return row;
  });
  const unresolved = document.unresolved.filter(issue => {
    if (issue.node_id && removedNodes.has(issue.node_id)) return false;
    return !(issue.kind === 'unclassified_source' && issue.source_ids.length && issue.source_ids.every(id => excluded.has(id)));
  });
  return { ...document, source_handling, unresolved };
}
