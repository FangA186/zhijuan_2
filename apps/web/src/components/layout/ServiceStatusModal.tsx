import React from 'react';
import { X, RefreshCw, AlertTriangle, CheckCircle2, Loader2, Info } from 'lucide-react';
import { GenerationRuntimeState } from '../../types/job';
import { reasonLabel } from '../../lib/runtimeReasons';

interface ServiceStatusModalProps {
  isOpen: boolean;
  onClose: () => void;
  state: GenerationRuntimeState | null;
  checking: boolean;
  onRecheck: () => void;
}

export const ServiceStatusModal: React.FC<ServiceStatusModalProps> = ({
  isOpen, onClose, state, checking, onRecheck,
}) => {
  if (!isOpen) return null;

  const isOk = state?.versionConfirmed === true && state.ready === true;
  const isUnknown = !state || state.versionConfirmed !== true || state.ready === null;

  return (
    <div role="dialog" aria-modal="true" className="fixed inset-0 z-50 flex items-center justify-center bg-slate-900/50 backdrop-blur-xs p-4">
      <div className="bg-white rounded-2xl shadow-2xl max-w-lg w-full border border-slate-200 overflow-hidden animate-in fade-in zoom-in-95 duration-150">
        <div className="px-6 py-4 border-b border-slate-100 flex items-center justify-between bg-slate-50/70">
          <div className="flex items-center gap-2">
            <Info className="w-5 h-5 text-indigo-600" />
            <h3 className="font-bold text-slate-800 text-base">系统服务运行状态诊断</h3>
          </div>
          <button onClick={onClose} className="text-slate-400 hover:text-slate-600 p-1 rounded-lg hover:bg-slate-100 transition cursor-pointer">
            <X className="w-5 h-5" />
          </button>
        </div>

        <div className="p-6 space-y-4 text-sm text-slate-600">
          <div className="flex items-center justify-between p-3.5 rounded-xl border bg-slate-50 border-slate-200">
            <div className="flex items-center gap-3">
              {checking ? (
                <Loader2 className="w-5 h-5 text-indigo-600 animate-spin" />
              ) : isOk ? (
                <CheckCircle2 className="w-5 h-5 text-emerald-600" />
              ) : (
                <AlertTriangle className="w-5 h-5 text-amber-600" />
              )}
              <div>
                <div className="font-semibold text-slate-900">
                  {checking ? '正在检测服务连通性…' : isOk ? '出题生成服务完全就绪' : isUnknown ? '服务状态尚未核验确认' : '生成服务当前不可用'}
                </div>
                <div className="text-xs text-slate-500 mt-0.5">
                  {state?.versionConfirmed ? '服务端版本契约匹配' : '未收到受信服务端有效应答'}
                </div>
              </div>
            </div>
            <button
              onClick={onRecheck}
              disabled={checking}
              className="px-3 py-1.5 text-xs font-semibold rounded-lg bg-white border border-slate-200 hover:bg-slate-50 text-indigo-700 flex items-center gap-1 shadow-2xs transition disabled:opacity-50 cursor-pointer"
            >
              <RefreshCw className={`w-3.5 h-3.5 ${checking ? 'animate-spin' : ''}`} />
              重新检测
            </button>
          </div>

          <div className="space-y-2">
            <span className="text-xs font-semibold text-slate-500 uppercase tracking-wider">诊断细节原因码</span>
            {(!state || !state.reasonCodes || state.reasonCodes.length === 0) ? (
              <div className="text-xs text-slate-500 bg-slate-50 p-3 rounded-lg border border-slate-100">
                暂无阻塞原因码。
              </div>
            ) : (
              <ul className="space-y-1.5">
                {state.reasonCodes.map((code, idx) => (
                  <li key={idx} className="flex items-start gap-2 text-xs bg-rose-50/70 border border-rose-100 text-rose-800 p-2.5 rounded-lg">
                    <span className="font-mono font-bold text-rose-600 shrink-0">[{code}]</span>
                    <span>{reasonLabel(code)}</span>
                  </li>
                ))}
              </ul>
            )}
          </div>

          <div className="text-xs text-slate-400 bg-slate-50/50 p-3 rounded-lg border border-slate-100">
            提示：此处为受信运行环境与 Worker 探针检测。若服务未就绪，仍可进行教材选择、考查范围配置及题型调整；仅在正式发起 AI 蓝图与命题时会进行门禁拦截。
          </div>
        </div>

        <div className="px-6 py-3 bg-slate-50 border-t border-slate-100 flex justify-end">
          <button
            onClick={onClose}
            className="px-4 py-2 bg-slate-200 hover:bg-slate-300 text-slate-700 text-xs font-semibold rounded-xl transition cursor-pointer"
          >
            关闭
          </button>
        </div>
      </div>
    </div>
  );
};
