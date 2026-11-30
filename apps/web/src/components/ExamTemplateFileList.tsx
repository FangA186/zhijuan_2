import React from 'react';
import { FileText, Plus, Trash2, Sparkles } from 'lucide-react';

interface ExamTemplateFileListProps {
  files: File[];
  onRemoveFile: (index: number) => void;
  onAddMore: () => void;
  onStartParse: () => void;
  onReset: () => void;
}

export const ExamTemplateFileList: React.FC<ExamTemplateFileListProps> = ({
  files,
  onRemoveFile,
  onAddMore,
  onStartParse,
  onReset,
}) => {
  const isImage = (file: File) => file.type.startsWith('image/') || /\.(png|jpe?g|webp|bmp)$/i.test(file.name);

  return (
    <div className="border border-slate-200 bg-slate-50/70 rounded-2xl p-4 space-y-3.5">
      <div className="flex items-center justify-between">
        <div className="text-xs font-bold text-slate-800 flex items-center gap-1.5">
          <span>已选择 {files.length} 个文件/图片</span>
          <span className="text-[11px] text-slate-500 font-normal">（将按顺序合并识别全卷结构）</span>
        </div>
        <button
          type="button"
          onClick={onReset}
          className="text-xs text-slate-400 hover:text-slate-600 cursor-pointer"
        >
          清空重选
        </button>
      </div>

      <div className="grid grid-cols-2 sm:grid-cols-3 gap-2.5 max-h-56 overflow-y-auto pr-1">
        {files.map((file, idx) => {
          const imgType = isImage(file);
          const previewUrl = imgType ? URL.createObjectURL(file) : null;
          return (
            <div
              key={`${file.name}-${idx}`}
              className="relative group bg-white border border-slate-200 rounded-xl p-2 flex flex-col justify-between shadow-2xs"
            >
              <div className="flex items-center gap-2 min-w-0">
                {imgType && previewUrl ? (
                  <img
                    src={previewUrl}
                    alt={file.name}
                    className="w-10 h-12 object-cover rounded bg-slate-100 shrink-0 border border-slate-200"
                    onLoad={() => URL.revokeObjectURL(previewUrl)}
                  />
                ) : (
                  <div className="w-10 h-12 rounded bg-brand-50 text-brand-600 flex items-center justify-center shrink-0 border border-brand-100">
                    <FileText className="w-5 h-5" />
                  </div>
                )}
                <div className="min-w-0 flex-1">
                  <div className="text-[11px] font-bold text-slate-700 flex items-center gap-1">
                    <span className="bg-brand-100 text-brand-700 text-[10px] px-1 rounded font-semibold">
                      第 {idx + 1} 页
                    </span>
                  </div>
                  <div className="text-xs text-slate-800 truncate font-medium mt-0.5" title={file.name}>
                    {file.name}
                  </div>
                  <div className="text-[10px] text-slate-400">
                    {(file.size / 1024).toFixed(0)} KB
                  </div>
                </div>
              </div>
              <button
                type="button"
                onClick={() => onRemoveFile(idx)}
                className="absolute top-1.5 right-1.5 p-1 rounded-md text-slate-300 hover:text-red-600 hover:bg-red-50 transition cursor-pointer"
                title="移除此文件"
              >
                <Trash2 className="w-3.5 h-3.5" />
              </button>
            </div>
          );
        })}

        <button
          type="button"
          onClick={onAddMore}
          className="border-2 border-dashed border-slate-300 hover:border-brand-500 hover:bg-brand-50/20 rounded-xl p-3 flex flex-col items-center justify-center gap-1 text-slate-500 hover:text-brand-600 transition cursor-pointer min-h-[58px]"
        >
          <Plus className="w-4 h-4" />
          <span className="text-[11px] font-medium">+ 继续添加照片/文件</span>
        </button>
      </div>

      <div className="flex items-center justify-end gap-2 pt-1 border-t border-slate-200/80">
        <button
          type="button"
          onClick={onStartParse}
          className="px-4 py-2 bg-brand-600 hover:bg-brand-700 text-white font-bold text-xs rounded-xl shadow-xs transition flex items-center gap-1.5 cursor-pointer"
        >
          <Sparkles className="w-3.5 h-3.5" />
          <span>开始智能解析结构 ({files.length} 个文件)</span>
        </button>
      </div>
    </div>
  );
};
