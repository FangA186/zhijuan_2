import React from 'react';
import { AlertCircle, Check, CheckCircle2, Cpu } from 'lucide-react';
import { ExamSection } from '../types/spec';
import { ParsedExamTemplate } from './examTemplateTypes';

interface ExamTemplateParsedViewProps {
  parsedTemplate: ParsedExamTemplate;
  onReset: () => void;
  onApply: () => void;
}

const questionTypeLabel = (type: ExamSection['question_type']) => {
  const labels: Record<string, string> = {
    single_choice: '单选题',
    multiple_choice: '多选题',
    fill_blank: '填空题',
    solution: '解答题',
    true_false: '判断题',
    essay: '写作题',
    short_answer: '简答题',
    material_group: '综合题',
  };
  return labels[type] || '综合题';
};

export const ExamTemplateParsedView: React.FC<ExamTemplateParsedViewProps> = ({
  parsedTemplate,
  onReset,
  onApply,
}) => (
  <div className="border border-emerald-300 bg-emerald-50/40 rounded-2xl p-5 space-y-4">
    <div className="flex items-center justify-between">
      <div className="flex items-center gap-2.5">
        <div className="w-8 h-8 rounded-xl bg-emerald-100 text-emerald-700 flex items-center justify-center font-bold">
          <CheckCircle2 className="w-5 h-5" />
        </div>
        <div>
          <div className="flex items-center gap-2">
            <span className="text-xs font-bold text-emerald-800">试卷结构已提取</span>
            <span className="px-2 py-0.5 rounded-full text-[10px] font-bold bg-blue-100 text-blue-700 flex items-center gap-1 border border-blue-200">
              <Cpu className="w-3 h-3" /> 规则/OCR 识别 · 待核对
            </span>
          </div>
          <div className="text-sm font-bold text-slate-900 mt-0.5">{parsedTemplate.fileName}</div>
        </div>
      </div>
      <button
        type="button"
        onClick={onReset}
        className="text-xs text-slate-400 hover:text-slate-600 cursor-pointer"
      >
        重新上传
      </button>
    </div>

    {Boolean(parsedTemplate.warnings?.length) && (
      <div className="text-[11px] text-amber-800 bg-amber-50/90 border border-amber-200 px-3 py-2 rounded-xl flex items-center gap-2">
        <AlertCircle className="w-4 h-4 text-amber-600 shrink-0" />
        <div>
          {parsedTemplate.warnings.map((warning, index) => (
            <p key={index}>{warning}</p>
          ))}
        </div>
      </div>
    )}

    <div className="space-y-2 bg-white p-3.5 rounded-xl border border-emerald-200/80">
      <div className="text-xs font-bold text-slate-700 flex items-center justify-between">
        <span>
          识别结构：全卷共 {parsedTemplate.sections.reduce((a, s) => a + s.count, 0)} 题 · 满分{' '}
          {parsedTemplate.total_score} 分
        </span>
        <span className="text-slate-500 font-normal">考试时间：{parsedTemplate.duration_minutes} 分钟</span>
      </div>
      <div className="space-y-1.5 pt-1 max-h-56 overflow-y-auto pr-1">
        {parsedTemplate.sections.map((section, index) => (
          <div
            key={index}
            className="flex items-center justify-between text-xs text-slate-600 bg-slate-50 px-2.5 py-1.5 rounded-lg border border-slate-100"
          >
            <div className="flex items-center gap-2 min-w-0 pr-2">
              <span className="text-[10px] font-bold px-1.5 py-0.5 rounded shrink-0 bg-slate-200 text-slate-700">
                {questionTypeLabel(section.question_type)}
              </span>
              <span className="font-medium text-slate-800 truncate" title={section.title}>
                {section.title}
              </span>
            </div>
            <div className="text-slate-500 font-mono text-[11px] shrink-0">
              共 {section.count} 题 ·{' '}
              {section.total_score_x100
                ? `共 ${(section.total_score_x100 / 100).toFixed(1).replace(/\.0$/, '')} 分`
                : `每题 ${(section.score_each_x100 / 100).toFixed(1).replace(/\.0$/, '')} 分`}
            </div>
          </div>
        ))}
      </div>
    </div>

    <div className="flex justify-end gap-2 pt-1">
      <button
        type="button"
        onClick={onApply}
        className="px-5 py-2.5 bg-brand-600 hover:bg-brand-700 text-white font-bold text-xs rounded-xl shadow-xs transition flex items-center gap-1.5 cursor-pointer"
      >
        <Check className="w-4 h-4" />
        <span>套用此模板结构出卷</span>
      </button>
    </div>
  </div>
);
