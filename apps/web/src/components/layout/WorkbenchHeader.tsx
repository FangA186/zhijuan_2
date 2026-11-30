import React, { useState } from 'react';
import { Menu, Plus, User, Shield, CheckCircle2, AlertTriangle, Loader2 } from 'lucide-react';
import { GenerationRuntimeState } from '../../types/job';
import { UserRole } from '../../types/workbench';
import { ThemeSwitcher } from '../ThemeSwitcher';
import { ServiceStatusModal } from './ServiceStatusModal';

interface WorkbenchHeaderProps {
  onOpenMobileSidebar: () => void;
  titleInfo?: string;
  currentRole: UserRole;
  onRoleChange: (role: UserRole) => void;
  onNewExam: () => void;
  showNewExamButton: boolean;
  generationState: GenerationRuntimeState | null;
  generationChecking: boolean;
  onRecheckGeneration: () => void;
}

export const WorkbenchHeader: React.FC<WorkbenchHeaderProps> = ({
  onOpenMobileSidebar,
  titleInfo,
  currentRole,
  onRoleChange,
  onNewExam,
  showNewExamButton,
  generationState,
  generationChecking,
  onRecheckGeneration,
}) => {
  const [isStatusModalOpen, setIsStatusModalOpen] = useState(false);

  const isOk = generationState?.versionConfirmed === true && generationState.ready === true;
  const isUnknown = !generationState || generationState.versionConfirmed !== true || generationState.ready === null;

  return (
    <>
      <header className="sticky top-0 z-20 h-16 bg-white/90 backdrop-blur-md border-b border-slate-200 shadow-2xs px-3 sm:px-6 flex items-center justify-between overflow-x-hidden">
        {/* Left: Mobile menu toggle & title */}
        <div className="flex items-center gap-2 sm:gap-3 min-w-0">
          <button
            onClick={onOpenMobileSidebar}
            className="md:hidden p-1.5 rounded-xl text-slate-600 hover:bg-slate-100 transition cursor-pointer shrink-0"
            aria-label="打开侧边菜单"
          >
            <Menu className="w-5 h-5" />
          </button>

          {titleInfo ? (
            <div className="flex items-center gap-1.5 px-2.5 py-1 rounded-xl bg-slate-100/80 border border-slate-200/60 text-xs font-semibold text-slate-700 min-w-0">
              <span className="w-2 h-2 rounded-full bg-indigo-500 animate-pulse shrink-0" />
              <span className="truncate max-w-[7rem] sm:max-w-md">{titleInfo}</span>
            </div>
          ) : (
            <span className="text-sm font-semibold text-slate-700 hidden sm:inline">工作台主页</span>
          )}
        </div>

        {/* Right: Actions, Service Status Pill & Role Switcher */}
        <div className="flex items-center gap-1.5 sm:gap-3 shrink-0">
          {showNewExamButton && (
            <button
              onClick={onNewExam}
              className="px-2.5 sm:px-3 py-1.5 bg-indigo-600 hover:bg-indigo-700 text-white font-semibold text-xs rounded-xl shadow-xs transition flex items-center gap-1 cursor-pointer"
            >
              <Plus className="w-3.5 h-3.5" />
              <span className="hidden sm:inline">新建试卷</span>
            </button>
          )}

          {/* Service status chip */}
          <button
            onClick={() => setIsStatusModalOpen(true)}
            className={`flex items-center gap-1 px-2 sm:px-2.5 py-1 rounded-xl text-xs font-medium border transition cursor-pointer ${
              generationChecking
                ? 'bg-slate-50 border-slate-200 text-slate-500'
                : isOk
                ? 'bg-emerald-50 border-emerald-200 text-emerald-700 hover:bg-emerald-100/60'
                : isUnknown
                ? 'bg-amber-50 border-amber-200 text-amber-700 hover:bg-amber-100/60'
                : 'bg-rose-50 border-rose-200 text-rose-700 hover:bg-rose-100/60'
            }`}
            title="点击查看生成服务运行环境诊断详情"
          >
            {generationChecking ? (
              <Loader2 className="w-3.5 h-3.5 animate-spin" />
            ) : isOk ? (
              <CheckCircle2 className="w-3.5 h-3.5 text-emerald-600" />
            ) : (
              <AlertTriangle className="w-3.5 h-3.5 text-amber-600" />
            )}
            <span className="hidden md:inline">
              {generationChecking ? '检测中' : isOk ? '生成服务就绪' : isUnknown ? '状态待确认' : '服务未就绪'}
            </span>
          </button>

          {/* Role switcher */}
          <div className="flex items-center bg-slate-100 p-0.5 sm:p-1 rounded-xl text-xs">
            <button
              onClick={() => onRoleChange('teacher')}
              className={`px-1.5 sm:px-2.5 py-1 rounded-lg flex items-center gap-1 transition cursor-pointer ${
                currentRole === 'teacher'
                  ? 'bg-white shadow-2xs text-indigo-700 font-bold'
                  : 'text-slate-500 hover:text-slate-800'
              }`}
              title="当前为命题教师工作视角"
            >
              <User className="w-3.5 h-3.5" />
              <span className="hidden sm:inline">命题教师</span>
            </button>
            <button
              onClick={() => onRoleChange('reviewer')}
              className={`px-1.5 sm:px-2.5 py-1 rounded-lg flex items-center gap-1 transition cursor-pointer ${
                currentRole === 'reviewer'
                  ? 'bg-white shadow-2xs text-purple-700 font-bold'
                  : 'text-slate-500 hover:text-slate-800'
              }`}
              title="当前为学科审核教师工作视角"
            >
              <Shield className="w-3.5 h-3.5" />
              <span className="hidden sm:inline">审核教师</span>
            </button>
          </div>
          <ThemeSwitcher />
        </div>
      </header>

      <ServiceStatusModal
        isOpen={isStatusModalOpen}
        onClose={() => setIsStatusModalOpen(false)}
        state={generationState}
        checking={generationChecking}
        onRecheck={onRecheckGeneration}
      />
    </>
  );
};
