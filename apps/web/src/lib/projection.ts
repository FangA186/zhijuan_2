import type { Block, GeneratedCandidate, QuestionPublic } from '../types/candidate';

function publicBlock(block: Block): Block {
  switch (block.type) {
    case 'text': return { type: 'text', text: block.text };
    case 'math': return { type: 'math', latex: block.latex };
    case 'asset': return { type: 'asset', asset_id: block.asset_id, alt: block.alt };
    case 'table': return { type: 'table', headers: [...block.headers], rows: block.rows.map(row => [...row]) };
    default: throw new Error('公开题面包含不支持的内容块，已停止生成学生预览。');
  }
}

/** Copy only the public-question schema fields, including nested questions and blocks. */
function publicQuestion(question: QuestionPublic): QuestionPublic {
  const publicMetadata = Object.fromEntries(
    ['section_id', 'section_title', 'section_order', 'order', 'template_slot_id', 'material_group_id']
      .filter(key => question[key as keyof QuestionPublic] !== undefined)
      .map(key => [key, question[key as keyof QuestionPublic]]),
  );
  return {
    local_id: question.local_id,
    kind: question.kind,
    ...publicMetadata,
    prompt: question.prompt.map(publicBlock),
    options: question.options.map(option => ({ id: option.id, content: option.content.map(publicBlock) })),
    score_x100: question.score_x100,
    material_ids: [...question.material_ids],
    children: question.children.map(publicQuestion),
    answer_space_lines: question.answer_space_lines,
  };
}

/** Teacher preview projection; the student API still requires a trusted server snapshot. */
export function makePublicProjection(candidate: GeneratedCandidate): QuestionPublic {
  return publicQuestion(candidate.public);
}

export function makeExamPublicProjection(candidates: GeneratedCandidate[]): QuestionPublic[] {
  return candidates.map(makePublicProjection);
}
