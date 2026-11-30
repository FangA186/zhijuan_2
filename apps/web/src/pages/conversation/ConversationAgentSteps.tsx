import { useState } from 'react';
import { BookOpen, ChevronDown, ChevronRight, FileSearch, Terminal } from 'lucide-react';

export interface AgentStepItem {
  id: string;
  type: 'question' | 'command' | 'tool' | 'parse';
  label: string;
  details?: string[] | string;
}

interface Props {
  steps?: AgentStepItem[];
  elapsed?: string;
}

export function ConversationAgentSteps({ steps, elapsed = '当前处理状态' }: Props) {
  const [open, setOpen] = useState(true);

  if (!steps?.length) return null;

  return (
    <div className="my-2.5">
      <button
        type="button"
        onClick={() => setOpen(!open)}
        className="group inline-flex items-center gap-1.5 rounded-full border border-zinc-200/90 bg-zinc-50 px-3 py-1 text-xs text-zinc-600 transition-all hover:border-zinc-400 hover:text-zinc-900"
      >
        <span className="flex h-2 w-2 rounded-full bg-zinc-900" />
        <span className="font-medium text-zinc-800">{elapsed}</span>
        <span className="text-zinc-400">·</span>
        <span className="text-zinc-500">{steps.length} 项状态记录</span>
        {open ? <ChevronDown size={13} className="text-zinc-400 group-hover:text-zinc-600" /> : <ChevronRight size={13} className="text-zinc-400 group-hover:text-zinc-600" />}
      </button>

      <div className={`size-morph-grid ${open ? 'expanded' : ''}`}>
        <div className="size-morph-content pt-2">
          <div className="rounded-xl border border-zinc-200 bg-zinc-50/80 p-3 text-xs space-y-2">
            {steps.map(step => (
              <div key={step.id} className="rounded-lg border border-zinc-200/70 bg-white p-2.5">
                <div className="flex items-center gap-2 font-medium text-zinc-800">
                  {step.type === 'command' ? (
                    <Terminal size={14} className="text-zinc-600 shrink-0" />
                  ) : step.type === 'parse' ? (
                    <FileSearch size={14} className="text-zinc-600 shrink-0" />
                  ) : (
                    <BookOpen size={14} className="text-zinc-600 shrink-0" />
                  )}
                  <span>{step.label}</span>
                </div>
                {step.details && (
                  <div className="mt-2 border-t border-zinc-100 pt-2 text-[11px] text-zinc-500 leading-relaxed">
                    {Array.isArray(step.details) ? (
                      <ul className="list-disc pl-4 space-y-0.5">
                        {step.details.map((d, i) => <li key={i}>{d}</li>)}
                      </ul>
                    ) : (
                      <p>{step.details}</p>
                    )}
                  </div>
                )}
              </div>
            ))}
          </div>
        </div>
      </div>
    </div>
  );
}
