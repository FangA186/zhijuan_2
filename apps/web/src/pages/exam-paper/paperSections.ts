import type { ExamSection } from '../../types/spec';
import type { GeneratedCandidate, QuestionPublic } from '../../types/candidate';

export interface PaperSectionGroup {
  id: string; title: string; candidates: GeneratedCandidate[]; score_x100: number; question_count: number;
}

export function questionScoreX100(question: QuestionPublic): number {
  return question.children.length ? question.children.reduce((sum, child) => sum + questionScoreX100(child), 0) : question.score_x100;
}

export function questionCount(question: QuestionPublic): number {
  return question.children.length ? question.children.reduce((sum, child) => sum + questionCount(child), 0) : 1;
}

export function hasSectionBindings(candidates: GeneratedCandidate[]): boolean {
  return candidates.some(candidate => candidate.public.section_id || candidate.public.section_title);
}

export function paperSectionGroups(sections: ExamSection[], candidates: GeneratedCandidate[]): PaperSectionGroup[] {
  const groups = sections.map(section => ({ id: section.id, title: section.title, candidates: [] as GeneratedCandidate[] }));
  const orphanGroups: typeof groups = [];
  for (const candidate of candidates) {
    const question = candidate.public;
    const group = groups.find(item => item.id === question.section_id || item.title === question.section_title) ||
      orphanGroups.find(item => item.id === (question.section_id || question.section_title || 'unknown'));
    if (group) group.candidates.push(candidate);
    else orphanGroups.push({ id: question.section_id || question.section_title || 'unknown', title: question.section_title || '未匹配的大题', candidates: [candidate] });
  }
  return [...groups, ...orphanGroups].map(group => {
    const ordered = group.candidates.map((candidate, index) => ({ candidate, index }))
      .sort((a, b) => (a.candidate.public.order ?? a.index + 1) - (b.candidate.public.order ?? b.index + 1))
      .map(item => item.candidate);
    return {
      ...group, candidates: ordered,
      score_x100: ordered.reduce((sum, item) => sum + questionScoreX100(item.public), 0),
      question_count: ordered.reduce((sum, item) => sum + questionCount(item.public), 0),
    };
  });
}
