import React from 'react';
import { BookOpen, Target, FileSpreadsheet, Sparkles, Check } from 'lucide-react';

interface WizardNavHeaderProps {
  currentStep: number;
  onSelectStep: (step: number) => void;
}

export const WizardNavHeader: React.FC<WizardNavHeaderProps> = ({ currentStep, onSelectStep }) => {
  const steps = [
    { num: 1, title: '教材与年级', icon: BookOpen },
    { num: 2, title: '考查范围', icon: Target },
    { num: 3, title: '题型与分值', icon: FileSpreadsheet },
    { num: 4, title: '规划与确认', icon: Sparkles },
  ];

  return (
    <div className="bg-white rounded-2xl border border-slate-200 shadow-2xs p-3 sm:p-4 mb-6">
      <div className="grid grid-cols-2 sm:grid-cols-4 gap-2 sm:gap-4">
        {steps.map((st) => {
          const isActive = currentStep === st.num;
          const isDone = currentStep > st.num;

          return (
            <button
              key={st.num}
              type="button"
              onClick={() => onSelectStep(st.num)}
              className={`flex items-center gap-2.5 p-2 sm:p-2.5 rounded-xl text-left transition cursor-pointer ${
                isActive
                  ? 'bg-indigo-50/80 border border-indigo-200 text-indigo-950 font-bold shadow-2xs'
                  : isDone
                  ? 'text-slate-700 hover:bg-slate-50'
                  : 'text-slate-400 hover:text-slate-600 hover:bg-slate-50'
              }`}
            >
              <div
                className={`w-7 h-7 rounded-lg flex items-center justify-center font-bold text-xs shrink-0 transition ${
                  isActive
                    ? 'bg-indigo-600 text-white shadow-xs'
                    : isDone
                    ? 'bg-emerald-100 text-emerald-700'
                    : 'bg-slate-100 text-slate-500'
                }`}
              >
                {isDone ? <Check className="w-4 h-4" /> : st.num}
              </div>
              <div className="truncate">
                <div className="text-[10px] text-slate-400 font-medium">步骤 0{st.num}</div>
                <div className="text-xs truncate">{st.title}</div>
              </div>
            </button>
          );
        })}
      </div>
    </div>
  );
};
