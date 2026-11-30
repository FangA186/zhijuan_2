import type { PaperContent } from '../../types/draftPaper';
import { unwrapScoringPlan } from './scoringGrid';
import { ScoringNumberGrid } from './ScoringNumberGrid';

export function ScoringProposalSummary({ proposal, content }: { proposal: unknown; content: PaperContent | null }) {
  const plan = unwrapScoringPlan(proposal);
  if (!plan) return <p role="alert">评分明细尚不可用，请重新读取后再应用。</p>;
  if (!content) return <p role="alert">正在读取试卷内容，请稍后重试。</p>;
  return <ScoringNumberGrid content={content} plan={plan} />;
}
