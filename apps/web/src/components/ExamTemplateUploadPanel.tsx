import React from 'react';
import { AlertCircle, RefreshCw, Sparkles, Upload } from 'lucide-react';
import { ParsedExamTemplate } from './examTemplateTypes';
import { ExamTemplateFileList } from './ExamTemplateFileList';
import { ExamTemplateParsedView } from './ExamTemplateParsedView';

interface ExamTemplateUploadPanelProps {
  inputRef: React.RefObject<HTMLInputElement | null>;
  selectedFiles: File[];
  isParsing: boolean;
  parseError: string | null;
  parsedTemplate: ParsedExamTemplate | null;
  onFileChange: (event: React.ChangeEvent<HTMLInputElement>) => void;
  onDrop: (event: React.DragEvent) => void;
  onRetry: () => void;
  onChooseAgain: () => void;
  onReset: () => void;
  onApply: () => void;
  onRemoveFile: (index: number) => void;
  onStartParse: () => void;
}

export const ExamTemplateUploadPanel: React.FC<ExamTemplateUploadPanelProps> = ({
  inputRef,
  selectedFiles,
  isParsing,
  parseError,
  parsedTemplate,
  onFileChange,
  onDrop,
  onRetry,
  onChooseAgain,
  onReset,
  onApply,
  onRemoveFile,
  onStartParse,
}) => (
  <div className="space-y-4">
    <input
      ref={inputRef}
      type="file"
      multiple
      accept=".docx,.txt,.json,.md,image/*,.png,.jpg,.jpeg,.webp"
      onChange={onFileChange}
      className="hidden"
    />

    {isParsing ? (
      <div className="border-2 border-dashed border-brand-300 bg-brand-50/20 rounded-2xl p-8 text-center transition flex flex-col items-center justify-center gap-3">
        <div className="w-12 h-12 rounded-2xl bg-brand-100 text-brand-600 flex items-center justify-center animate-spin">
          <Sparkles className="w-6 h-6" />
        </div>
        <div>
          <div className="text-sm font-bold text-brand-800">正在智能分析试卷结构与考点分值...</div>
          <div className="text-xs text-slate-400 mt-1">
            支持真题试卷多图照片与文档，正在通过高精度 OCR 提取大题划分、题型种类、分值与题量
          </div>
        </div>
      </div>
    ) : parseError ? (
      <div className="border border-red-200 bg-red-50/60 rounded-2xl p-6 space-y-4">
        <div className="flex items-start gap-3">
          <div className="w-9 h-9 rounded-xl bg-red-100 text-red-600 flex items-center justify-center shrink-0">
            <AlertCircle className="w-5 h-5" />
          </div>
          <div className="space-y-1 flex-1">
            <div className="text-sm font-bold text-red-800">试卷模板识别异常</div>
            <div className="text-xs text-red-600 leading-relaxed">{parseError}</div>
          </div>
        </div>
        <div className="flex justify-end gap-2 pt-1">
          <button
            type="button"
            onClick={onChooseAgain}
            className="px-4 py-2 border border-slate-300 bg-white hover:bg-slate-50 text-slate-700 text-xs font-semibold rounded-xl transition cursor-pointer"
          >
            重新选择文件
          </button>
          {selectedFiles.length > 0 && (
            <button
              type="button"
              onClick={onRetry}
              className="px-4 py-2 bg-brand-600 hover:bg-brand-700 text-white text-xs font-bold rounded-xl transition flex items-center gap-1.5 cursor-pointer"
            >
              <RefreshCw className="w-3.5 h-3.5" />
              <span>重试解析</span>
            </button>
          )}
        </div>
      </div>
    ) : parsedTemplate ? (
      <ExamTemplateParsedView
        parsedTemplate={parsedTemplate}
        onReset={onReset}
        onApply={onApply}
      />
    ) : selectedFiles.length > 0 ? (
      <ExamTemplateFileList
        files={selectedFiles}
        onRemoveFile={onRemoveFile}
        onAddMore={() => inputRef.current?.click()}
        onStartParse={onStartParse}
        onReset={onReset}
      />
    ) : (
      <div
        onDragOver={(event) => event.preventDefault()}
        onDrop={onDrop}
        onClick={() => inputRef.current?.click()}
        className="border-2 border-dashed border-slate-300 hover:border-brand-500 hover:bg-brand-50/20 rounded-2xl p-8 text-center cursor-pointer transition flex flex-col items-center justify-center gap-3 group"
      >
        <div className="w-12 h-12 rounded-2xl bg-slate-100 group-hover:bg-brand-100 text-slate-500 group-hover:text-brand-600 flex items-center justify-center transition">
          <Upload className="w-6 h-6" />
        </div>
        <div>
          <div className="text-sm font-bold text-slate-800 group-hover:text-brand-700">
            点击或拖拽上传真题试卷（支持多图 / 文档）
          </div>
          <div className="text-xs text-slate-400 mt-1">
            支持手机拍摄的试卷多张照片（.png, .jpg, .webp）或 Word (.docx)、文本 (.txt)
          </div>
        </div>
        <div className="px-3 py-1 bg-slate-100 rounded-full text-[11px] text-slate-600 font-medium">
          多张照片将自动合并识别各版面大题、题型与分值
        </div>
      </div>
    )}
  </div>
);
