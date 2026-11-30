import React from 'react';
import {
  Sparkles, FileText, History, CheckSquare,
  Wrench, Activity, RotateCcw, X, GraduationCap,
} from 'lucide-react';
import { AppView } from '../../types/workbench';

interface WorkbenchSidebarProps {
  currentView: AppView;
  onNavigate: (view: AppView) => void;
  isOpenMobile: boolean;
  onCloseMobile: () => void;
  hasActiveJob: boolean;
  onResetData: () => void;
}

export const WorkbenchSidebar: React.FC<WorkbenchSidebarProps> = ({
  currentView,
  onNavigate,
  isOpenMobile,
  onCloseMobile,
  hasActiveJob,
  onResetData,
}) => {
  const navItems: { id: AppView; label: string; icon: React.ComponentType<{ className?: string }>; badge?: string }[] = [
    { id: 'setup', label: '新建试卷', icon: Sparkles },
    { id: 'paper', label: '当前试卷', icon: FileText, badge: hasActiveJob ? '生成中' : undefined },
    { id: 'history', label: '历史记录', icon: History },
    { id: 'review', label: '试卷审核', icon: CheckSquare },
  ];

  const handleItemClick = (view: AppView) => {
    onNavigate(view);
    onCloseMobile();
  };

  const handleResetClick = () => {
    if (window.confirm('确定要重置当前工作台数据为初始九年级数学样例吗？此操作仅用于开发调试。')) {
      onResetData();
      onCloseMobile();
    }
  };

  const sidebarContent = (
    <div className="flex flex-col h-full bg-slate-900 text-slate-200 w-56 select-none border-r border-slate-800">
      {/* Brand */}
      <div className="h-16 flex items-center justify-between px-4 border-b border-slate-800/80 bg-slate-950/40">
        <div className="flex items-center gap-2.5">
          <div className="w-8 h-8 rounded-xl bg-gradient-to-tr from-indigo-600 to-purple-600 flex items-center justify-center text-white shadow-md shadow-indigo-500/20">
            <GraduationCap className="w-4 h-4" />
          </div>
          <div>
            <span className="font-bold text-base text-white tracking-tight">知卷</span>
            <span className="ml-1 text-[10px] font-medium text-indigo-400 bg-indigo-950/80 px-1.5 py-0.5 rounded border border-indigo-800/50">AI 命题</span>
          </div>
        </div>
        <button
          onClick={onCloseMobile}
          className="md:hidden text-slate-400 hover:text-white p-1 rounded-lg hover:bg-slate-800 transition"
        >
          <X className="w-5 h-5" />
        </button>
      </div>

      {/* Main Navigation */}
      <div className="flex-1 py-4 px-2 space-y-1 overflow-y-auto">
        <div className="px-2 py-1 text-[11px] font-semibold text-slate-500 uppercase tracking-wider">业务流程</div>
        {navItems.map((item) => {
          const Icon = item.icon;
          const isActive = currentView === item.id;
          return (
            <button
              key={item.id}
              onClick={() => handleItemClick(item.id)}
              className={`w-full flex items-center justify-between px-3 py-2.5 rounded-xl text-xs font-medium transition cursor-pointer ${
                isActive
                  ? 'bg-indigo-600 text-white font-semibold shadow-xs shadow-indigo-600/30'
                  : 'text-slate-300 hover:bg-slate-800/70 hover:text-white'
              }`}
            >
              <div className="flex items-center gap-2.5">
                <Icon className={`w-4 h-4 ${isActive ? 'text-white' : 'text-slate-400'}`} />
                <span>{item.label}</span>
              </div>
              {item.badge && (
                <span className="px-1.5 py-0.5 text-[10px] font-bold rounded-full bg-amber-400 text-slate-900 animate-pulse">
                  {item.badge}
                </span>
              )}
            </button>
          );
        })}

        {/* Developer tools section in DEV */}
        {import.meta.env.DEV && (
          <div className="pt-4 mt-4 border-t border-slate-800/80 space-y-1">
            <div className="px-2 py-1 text-[11px] font-semibold text-slate-500 uppercase tracking-wider flex items-center gap-1">
              <Wrench className="w-3 h-3" />
              <span>开发与调试</span>
            </div>
            <button
              onClick={() => handleItemClick('project')}
              className={`w-full flex items-center gap-2.5 px-3 py-2 rounded-xl text-xs font-medium transition cursor-pointer ${
                currentView === 'project' ? 'bg-indigo-600 text-white font-semibold' : 'text-slate-400 hover:bg-slate-800/70 hover:text-white'
              }`}
            >
              <Activity className="w-4 h-4" />
              <span>项目进展看板</span>
            </button>
            <button
              onClick={() => handleItemClick('debug')}
              className={`w-full flex items-center gap-2.5 px-3 py-2 rounded-xl text-xs font-medium transition cursor-pointer ${
                currentView === 'debug' ? 'bg-indigo-600 text-white font-semibold' : 'text-slate-400 hover:bg-slate-800/70 hover:text-white'
              }`}
            >
              <Activity className="w-4 h-4" />
              <span>原始流调试</span>
            </button>
            <button
              onClick={handleResetClick}
              className="w-full flex items-center gap-2.5 px-3 py-2 rounded-xl text-xs font-medium text-slate-400 hover:bg-rose-950/40 hover:text-rose-300 transition cursor-pointer"
            >
              <RotateCcw className="w-4 h-4" />
              <span>重置示例数据</span>
            </button>
          </div>
        )}
      </div>

      {/* Footer info */}
      <div className="p-3 border-t border-slate-800/80 text-[11px] text-slate-500 text-center">
        <span>知卷 v1.4 · 教师工作台</span>
      </div>
    </div>
  );

  return (
    <>
      {/* Desktop sidebar */}
      <aside className="hidden md:flex flex-col shrink-0 fixed inset-y-0 left-0 z-30">
        {sidebarContent}
      </aside>

      {/* Mobile drawer */}
      {isOpenMobile && (
        <div className="fixed inset-0 z-50 md:hidden">
          <div className="fixed inset-0 bg-slate-950/60 backdrop-blur-xs transition-opacity" onClick={onCloseMobile} />
          <div className="fixed inset-y-0 left-0 max-w-full flex animate-in slide-in-from-left duration-200">
            {sidebarContent}
          </div>
        </div>
      )}
    </>
  );
};
