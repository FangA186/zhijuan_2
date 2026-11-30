import React from 'react';
import type { PaperSectionGroup } from './paperSections';

export const ExamPaperSectionScoreboard: React.FC<{ groups: PaperSectionGroup[]; totalScore: string }> = ({ groups, totalScore }) => {
  const currentTotal = groups.reduce((sum, group) => sum + group.score_x100, 0) / 100;
  return <div className="border border-slate-400 text-center text-xs">
    <div className="grid grid-cols-[minmax(0,1fr)_5rem] bg-slate-100 font-bold">
      <div className="p-1">大题</div><div className="p-1">满分</div>
    </div>
    {groups.map((group, index) => <div key={group.id} className="grid grid-cols-[minmax(0,1fr)_5rem] border-t border-slate-200">
      <div className="break-words p-1 text-left">{index + 1}. {group.title}</div><div className="p-1">{group.score_x100 / 100}</div>
    </div>)}
    <div className="grid grid-cols-[minmax(0,1fr)_5rem] border-t border-slate-400 font-bold">
      <div className="p-1 text-left">当前合计</div><div className="p-1">{currentTotal}</div>
    </div>
    <div className="grid grid-cols-[minmax(0,1fr)_5rem] border-t border-slate-200 font-semibold">
      <div className="p-1 text-left">计划满分</div><div className="p-1">{totalScore}</div>
    </div>
  </div>
}
