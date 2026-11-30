import React from 'react';
import type { ValidationRecord } from '../../types/validation';

const comparison = (match: boolean | null | undefined): string =>
  match === true ? '比对一致，仍需教师复核' : match === false ? '存在分歧，需教师复核' : '比对未知，需教师复核';

export const ExamEditorBlindEvidence: React.FC<{ validation: ValidationRecord | null }> = ({ validation }) => {
  // Explicit canonical null marks expired evidence; never revive a legacy report beside it.
  const canonical = validation && Object.prototype.hasOwnProperty.call(validation, 'blind_evidence');
  const report = canonical ? validation?.blind_evidence : validation?.blind_solve;
  if (!report) return <p role="status" className="rounded-xl border border-amber-200 bg-amber-50 p-3 text-xs text-amber-900">
    当前版本未重新盲解或证据缺失；旧证据已失效，不能据此认定答案正确。
  </p>;
  const reportedDuration = typeof report.duration_ms === 'number' && Number.isFinite(report.duration_ms) && report.duration_ms > 0;
  const children = 'children' in report && Array.isArray(report.children) ? report.children : [];
  return <div className="space-y-3 text-xs">
    <div className="rounded-xl border border-indigo-200 bg-indigo-50 p-3 space-y-1 text-indigo-900">
      <h3 className="font-bold">{canonical ? '服务端盲解比对记录' : '模拟 / 旧格式盲解展示'}</h3>
      <p>{canonical ? '显示服务端提供的可核实字段；模型比对不能替代数学证明或教师审核。' : '模拟 / 旧格式记录不计作真实盲解验收。'}</p>
      <p>模型：{report.model_id || '未报告'}；{report.is_same_model === true ? '同模型比对' : report.is_same_model === false ? '不同模型比对' : '模型关系未报告'}</p>
      <p>{reportedDuration ? `报告耗时：${report.duration_ms} ms` : '耗时未报告（不将缺失值或默认零值当作实测耗时）。'}</p>
    </div>
    <div className="rounded-xl border border-slate-200 bg-slate-50 p-3 space-y-2">
      <p className="font-semibold">与参考答案比对：{comparison(report.match_reference)}</p>
      <p className="break-words">{typeof report.derived_answer === 'string' && report.derived_answer.trim()
        ? `服务端报告的推导答案：${report.derived_answer}` : '服务端未提供推导答案，不补造答案内容。'}</p>
      {children.map(child => <p key={child.local_question_id}>子题 {child.local_question_id}：{comparison(child.match_reference)}</p>)}
    </div>
    {Array.isArray(report.steps) && report.steps.length > 0 && <div className="space-y-1">
      <p className="font-semibold">服务端报告的简短可核验步骤：</p>
      {report.steps.map((step, index) => <p key={index} className="rounded bg-slate-50 p-2 text-slate-600">
        第 {index + 1} 条：{('text' in step && typeof step.text === 'string' ? step.text.trim() : '')
          || step.description?.trim() || '未提供可核验步骤文本。'}
      </p>)}
    </div>}
  </div>;
};
