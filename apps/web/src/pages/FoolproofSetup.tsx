import React from 'react';
import { Sparkles } from 'lucide-react';
import { ExamSpec } from '../types/spec';
import { FoolproofSetupForm } from './foolproof-setup/FoolproofSetupForm';
import { useFoolproofSetupBase } from './foolproof-setup/useFoolproofSetupBase';

interface FoolproofSetupProps {
  onStartGeneration: (spec: ExamSpec) => void;
  generationConfigured: boolean;
}

export const FoolproofSetup: React.FC<FoolproofSetupProps> = props => {
  const state = useFoolproofSetupBase();
  if (!state.spec && state.loadError) return (
    <div role="alert" className="mx-auto max-w-xl p-6 mt-10 rounded-xl border border-rose-200 bg-white text-sm text-slate-700">
      <p>{state.loadError}</p>
      <button type="button" onClick={() => void state.reloadSpec()} className="mt-4 rounded-lg bg-brand-600 px-4 py-2 font-semibold text-white">重新读取草稿</button>
    </div>
  );
  if (!state.spec) return (
    <div className="flex items-center justify-center p-12 text-slate-500 text-sm">
      <Sparkles className="w-5 h-5 animate-spin mr-2 text-brand-500" />正在准备备课出卷工作台...
    </div>
  );
  return <FoolproofSetupForm state={{ ...state, spec: state.spec }} {...props} />;
};
