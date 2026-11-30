import type { ConversationWorkflow } from '../../types/conversation';

const stages: Record<string, string> = {
  specification: '补充出卷规格', template_confirmation: '核对并确认模板', planning: '规划试卷',
  ready: '出卷准备就绪', generating: '正在生成试卷', rendering: '生成试卷文件', completed: '试卷已生成',
  blocked: '等待补充或确认', reconciling: '结果待核对', failed: '出卷未完成',
};
const fields: Record<string, string> = {
  education_stage: '学段', stage: '学段', grade: '年级', grade_label: '年级',
  subject: '学科', subject_code: '学科', subject_label: '学科', textbook: '教材版本',
  curriculum_system: '课程体系', semester: '学期', term: '学期', scope: '命题范围',
  total_score_x100: '试卷总分', duration_minutes: '考试时长', template_confirmation: '模板确认',
};
export function ConversationWorkflowStatus({ workflow }: { workflow: ConversationWorkflow }) {
  return <article aria-label="当前会话出卷流程" className="max-w-2xl rounded-2xl border border-slate-200 bg-white p-4 text-xs leading-5 text-slate-600">
    <h2 className="text-sm font-semibold text-slate-900">{stages[workflow.stage] || '当前流程状态'}</h2>
    <p className="mt-2 whitespace-pre-wrap break-words">{workflow.summary}</p>
    {Boolean(workflow.missing_fields?.length) && <p className="mt-2 break-words text-amber-800">
      还需提供或确认：{workflow.missing_fields!.map(field => fields[field.replace(/^spec\./, '')] || field).join('、')}。请在对话中补充。
    </p>}
    <div className="mt-2 flex flex-wrap gap-x-4 gap-y-1 text-slate-500">
      {Number.isSafeInteger(workflow.spec_revision) && <span>规格版本 {workflow.spec_revision}</span>}
      {Number.isSafeInteger(workflow.confirmed_structure_version) && <span>已确认结构 v{workflow.confirmed_structure_version}</span>}
      {workflow.plan_id && <span>规划已登记</span>}
    </div>
  </article>;
}
