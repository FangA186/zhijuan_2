import React from 'react';
import { FileText, FileUp, Upload } from 'lucide-react';
import { ExamSection } from '../types/spec';

interface ExamStructurePanelProps {
  title: string;
  sections: ExamSection[];
  totalScore: string;
  durationMinutes: number | null;
  templateApplied?: { source: 'uploaded' | 'searched' | 'preset'; name: string } | null;
  onOpenTemplateModal: () => void;
  onUseDefaultPreset?: () => void;
  allowTemplateSelection?: boolean;
}

export const ExamStructurePanel: React.FC<ExamStructurePanelProps> = ({
  title,
  sections,
  totalScore,
  durationMinutes,
  templateApplied,
  onOpenTemplateModal,
  onUseDefaultPreset,
  allowTemplateSelection = true,
}) => {
  const totalQuestions = sections.reduce((sum, section) => sum + section.count, 0);

  if (!templateApplied) {
    return (
      <div className="p-6 rounded-2xl bg-white border border-slate-200 shadow-2xs space-y-4">
        <div className="flex items-center justify-between">
          <div className="flex items-center gap-2">
            <div className="w-8 h-8 rounded-xl bg-slate-100 text-slate-600 flex items-center justify-center font-bold text-xs">
              <FileText className="w-4 h-4" />
            </div>
            <div>
              <div className="text-sm font-bold text-slate-900">{title}</div>
              <div className="text-xs text-slate-500">
              {allowTemplateSelection ? '尚未导入试卷模板 · 请上传完整参考卷并主动确认结构' : '请先在第二步上传完整参考卷，并主动确认结构'}
              </div>
            </div>
          </div>
        </div>

        {allowTemplateSelection && <div
          onClick={onOpenTemplateModal}
          className="border-2 border-dashed border-slate-300 hover:border-brand-500 hover:bg-brand-50/20 rounded-2xl p-6 text-center cursor-pointer transition flex flex-col items-center justify-center gap-3 group"
        >
          <div className="w-12 h-12 rounded-2xl bg-brand-50 group-hover:bg-brand-100 text-brand-600 flex items-center justify-center transition">
            <Upload className="w-6 h-6" />
          </div>
          <div>
            <div className="text-sm font-bold text-slate-800 group-hover:text-brand-700">
              上传试卷模板（支持多图真题照片 / Word / 文本）
            </div>
            <div className="text-xs text-slate-500 mt-1 max-w-md mx-auto leading-relaxed">
              支持手机拍摄的多张真题试卷照片（第1页、第2页...）或 Word / 文档，AI 将自动识别全卷大题划分、题型种类与分值分布
            </div>
          </div>
          <div className="flex items-center gap-2 pt-1 flex-wrap justify-center">
            <button
              type="button"
              onClick={(e) => {
                e.stopPropagation();
                onOpenTemplateModal();
              }}
              className="px-4 py-2 bg-brand-600 hover:bg-brand-700 text-white font-bold text-xs rounded-xl shadow-xs transition flex items-center gap-1.5 cursor-pointer"
            >
              <FileUp className="w-4 h-4" />
              <span>上传试卷模板 (支持多图)</span>
            </button>
            {onUseDefaultPreset && (
              <button
                type="button"
                onClick={(e) => {
                  e.stopPropagation();
                  onUseDefaultPreset();
                }}
                className="px-3.5 py-2 bg-slate-50 hover:bg-slate-100 text-slate-700 border border-slate-300 text-xs font-semibold rounded-xl transition cursor-pointer"
              >
                暂不上传，使用学科标准结构
              </button>
            )}
          </div>
        </div>}
      </div>
    );
  }

  return (
    <div className="p-5 rounded-2xl bg-white border border-slate-200 shadow-2xs space-y-3.5">
      <div className="flex items-center justify-between">
        <div className="flex items-center gap-2">
          <div className="w-7 h-7 rounded-lg bg-emerald-100 text-emerald-700 flex items-center justify-center font-bold text-xs">
            <FileText className="w-4 h-4" />
          </div>
          <div>
            <div className="flex items-center gap-2">
              <span className="text-sm font-bold text-slate-900">{title}</span>
              <span className="px-2 py-0.5 rounded-full text-[10px] font-bold bg-emerald-100 text-emerald-800 border border-emerald-200">
                已套用：{templateApplied.name}
              </span>
            </div>
            <div className="text-xs text-slate-500 mt-0.5">
              当前共 {sections.length} 个大题板块 · 全卷 {totalQuestions} 道题 · 满分 {totalScore} 分 ({durationMinutes || 90} 分钟)
            </div>
          </div>
        </div>
        {allowTemplateSelection && <button
          type="button"
          onClick={onOpenTemplateModal}
          className="px-3.5 py-1.5 bg-slate-50 hover:bg-slate-100 text-slate-700 border border-slate-300 font-semibold text-xs rounded-xl transition flex items-center gap-1.5 cursor-pointer"
        >
          <FileUp className="w-3.5 h-3.5 text-brand-600" />
          <span>更换/重新上传模板</span>
        </button>}
      </div>
      <div className="grid grid-cols-1 sm:grid-cols-3 gap-2.5 pt-1">
        {sections.map((section, index) => (
          <div
            key={section.id || index}
            className="px-3 py-2 rounded-xl bg-slate-50 border border-slate-200/80 text-xs flex items-center justify-between"
          >
            <span className="font-medium text-slate-800 truncate pr-2" title={section.title}>
              {section.title}
            </span>
            <span className="text-slate-400 shrink-0 font-medium">{section.count} 题</span>
          </div>
        ))}
      </div>
    </div>
  );
};
