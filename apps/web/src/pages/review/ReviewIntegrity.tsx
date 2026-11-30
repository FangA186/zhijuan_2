import React from 'react';
import { Hash } from 'lucide-react';

export const ReviewIntegrity: React.FC = () => (
  <div className="bg-white p-5 rounded-2xl border border-slate-200 shadow-xs space-y-3">
    <h3 className="font-bold text-sm text-slate-900 flex items-center gap-2">
      <Hash className="w-4 h-4 text-brand-600" />
      试卷版本与印刷核验状态
    </h3>
    <div className="grid grid-cols-1 md:grid-cols-2 gap-4 text-xs font-mono">
      <div className="p-3 bg-slate-50 border border-slate-200 rounded-xl space-y-1">
        <div className="text-slate-500 font-sans font-semibold">整卷版本核验：未验证</div>
        <div className="text-slate-800 font-sans">此处未取得受信整卷快照指纹与审批记录。</div>
        <div className="text-[10px] text-amber-700 font-sans">各题当前结构检查与证据见下方服务端检查清单。</div>
      </div>
      <div className="p-3 bg-slate-50 border border-slate-200 rounded-xl space-y-1">
        <div className="text-slate-500 font-sans font-semibold">印刷与导出版式核验：未验证</div>
        <div className="text-slate-800 font-sans">尚无正式 PDF 产物或版面预检报告。</div>
        <div className="text-[10px] text-amber-700 font-sans">当前草稿预览不能证明印刷版面完整或导出一致。</div>
      </div>
    </div>
  </div>
);
