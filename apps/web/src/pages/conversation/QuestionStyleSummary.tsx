import type { DraftPaper } from '../../types/draftPaper';
import { QUESTION_STYLES,type QuestionStyle } from '../../types/paperSetup';
export function QuestionStyleSummary({paper}:{paper:DraftPaper}) {
 const report=paper.question_style_report;if(!report)return null;
 return <details className="draft-warning"><summary>题目风格占比核对 · {report.count_matches?'标记数量符合目标':'需重新核对'}</summary>
   {report.error?<p role="alert">{report.error}</p>:<><p>共 {report.question_count} 道可独立作答小题。</p>
   <ul>{Object.entries(report.target_counts||{}).map(([style,count])=><li key={style}>{report.labels?.[style]||QUESTION_STYLES[style as QuestionStyle]||style}：目标 {count} 题，标记 {report.tagged_counts?.[style]||0} 题</li>)}</ul></>}
   <p>这里只核对题数。题目是否真正符合情景、探究等风格，仍需逐题复核。</p></details>;
}
