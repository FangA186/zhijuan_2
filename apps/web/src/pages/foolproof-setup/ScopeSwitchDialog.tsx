import React, { useEffect, useRef } from 'react';
import type { FoolproofSetupModel } from './FoolproofSetupModel';

export const ScopeSwitchDialog: React.FC<{ model: FoolproofSetupModel }> = ({ model }) => {
  const { pendingScopeSwitch, setPendingScopeSwitch, confirmScopeSwitch } = model;
  const dialog = useRef<HTMLDialogElement>(null);
  useEffect(() => {
    if (pendingScopeSwitch && !dialog.current?.open) dialog.current?.showModal();
  }, [pendingScopeSwitch]);
  if (!pendingScopeSwitch) return null;

  const { staleTextbook, staleTemplate, manual, nextSpec } = pendingScopeSwitch;
  const totalStale = staleTextbook.length + staleTemplate.length;
  const hasOnlyManual = totalStale === 0 && manual.length > 0;

  return (
    <dialog ref={dialog} aria-labelledby="scope-switch-title"
      onCancel={() => setPendingScopeSwitch(null)}
      className="w-[calc(100%-2rem)] max-w-xl max-h-[90dvh] rounded-2xl border border-indigo-200 p-0 shadow-2xl backdrop:bg-slate-900/60">
      <div className="flex max-h-[90dvh] flex-col p-5 text-sm text-slate-800 gap-4">
        <div>
          <h2 id="scope-switch-title" className="font-bold text-lg text-slate-900">确认切换学段或教材</h2>
          <p className="text-xs text-slate-500 mt-1">
            即将切换至 <span className="font-semibold text-indigo-700">{nextSpec.grade_label} · {nextSpec.textbook || '未选择教材'}</span>。请选择如何处理旧考查范围。
          </p>
        </div>

        <div className="min-h-0 overflow-y-auto break-words rounded-xl bg-slate-50 border border-slate-200 p-3.5 space-y-2">
          {totalStale > 0 && (
            <div className="text-xs text-rose-700 bg-rose-50/80 p-2.5 rounded-lg border border-rose-100">
              <span className="font-semibold">· 随旧教材/模板带入（共 {totalStale} 项，建议清除）：</span>
              <span className="text-rose-600 ml-1">{[...staleTextbook, ...staleTemplate].join('、')}</span>
            </div>
          )}
          {manual.length > 0 && (
            <div className="text-xs text-amber-800 bg-amber-50/80 p-2.5 rounded-lg border border-amber-100">
              <span className="font-semibold">· 手动补充/历史未标记项（共 {manual.length} 项）：</span>
              <span className="text-amber-700 ml-1">{manual.join('、')}</span>
            </div>
          )}
          {hasOnlyManual && (
            <div className="text-xs text-indigo-700 bg-indigo-50/80 p-2.5 rounded-lg border border-indigo-100">
              提示：旧考查项均为手动补充或历史未标记项。「清除失效项」将保留它们；若您希望完全基于新教材重新出卷，请点击「清空全部旧范围并切换」。
            </div>
          )}
        </div>

        <div className="flex flex-wrap items-center justify-end gap-2 pt-2 border-t border-slate-100">
          <button type="button" autoFocus onClick={() => setPendingScopeSwitch(null)}
            className="rounded-xl border border-slate-300 px-3.5 py-2 text-xs font-semibold text-slate-700 hover:bg-slate-50 transition cursor-pointer">
            取消切换
          </button>
          <button type="button" onClick={() => confirmScopeSwitch('reset')}
            className="rounded-xl bg-indigo-600 px-3.5 py-2 text-xs font-semibold text-white hover:bg-indigo-700 shadow-xs transition cursor-pointer">
            清空旧范围并切换
          </button>
          {totalStale > 0 && (
            <button type="button" onClick={() => confirmScopeSwitch('clear')}
              className="rounded-xl bg-rose-50 border border-rose-200 px-3.5 py-2 text-xs font-semibold text-rose-700 hover:bg-rose-100 transition cursor-pointer">
              清除失效项（保留手动）
            </button>
          )}
          <button type="button" onClick={() => confirmScopeSwitch('keep')}
            className="rounded-xl border border-slate-300 px-3.5 py-2 text-xs font-semibold text-slate-700 hover:bg-slate-50 transition cursor-pointer">
            保留旧范围全部项
          </button>
        </div>
      </div>
    </dialog>
  );
};
