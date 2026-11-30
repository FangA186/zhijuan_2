import React, { useState } from 'react';
import { ErrorBoundary } from './components/ErrorBoundary';
import { WorkbenchSidebar } from './components/layout/WorkbenchSidebar';
import { WorkbenchHeader } from './components/layout/WorkbenchHeader';
import { FoolproofSetup } from './pages/FoolproofSetup';
import { ExamPaperWorkbench } from './pages/ExamPaperWorkbench';
import { History } from './pages/History';
import { Review } from './pages/Review';
import { JobProgress } from './pages/JobProgress';
import ProjectOverview from './pages/ProjectOverview';
import { useAppState } from './app/useAppState';
import { ConversationalWorkbench } from './pages/ConversationalWorkbench';

const LegacyApp: React.FC = () => {
  const state = useAppState();
  const [isMobileSidebarOpen, setIsMobileSidebarOpen] = useState(false);

  return (
    <div className="min-h-screen bg-slate-50 flex font-sans antialiased text-slate-800 overflow-x-hidden">
      {/* 桌面左侧深色侧栏 (224px / w-56) 与移动端抽屉 */}
      <WorkbenchSidebar
        currentView={state.appView}
        onNavigate={state.setAppView}
        isOpenMobile={isMobileSidebarOpen}
        onCloseMobile={() => setIsMobileSidebarOpen(false)}
        hasActiveJob={state.isGenerating}
        onResetData={state.handleResetData}
      />

      {/* 主工作区（桌面左侧预留 224px 侧栏边距） */}
      <div className="flex-1 flex flex-col min-w-0 md:pl-56">
        <WorkbenchHeader
          onOpenMobileSidebar={() => setIsMobileSidebarOpen(true)}
          titleInfo={state.titleInfo}
          currentRole={state.currentRole}
          onRoleChange={state.setCurrentRole}
          onNewExam={state.handleNewExam}
          showNewExamButton={state.appView !== 'setup'}
          generationState={state.generationState}
          generationChecking={state.generationChecking}
          onRecheckGeneration={state.handleRecheckGeneration}
        />

        <main className="flex-1">
          {state.draftError && (
            <div role="alert" className="mx-auto max-w-5xl mt-4 px-4">
              <div className="rounded-2xl bg-rose-50 border border-rose-200 p-3.5 text-xs text-rose-800 font-medium shadow-2xs">
                {state.draftError}
              </div>
            </div>
          )}

          <ErrorBoundary>
            {state.appView === 'setup' && (
              <FoolproofSetup
                key={`setup-${state.draftReloadNonce}`}
                onStartGeneration={state.handleStartGeneration}
                generationConfigured={state.generationState?.configured === true}
              />
            )}

            {state.appView === 'paper' && state.draft && (
              <ExamPaperWorkbench
                spec={state.draft}
                candidates={state.candidates}
                isGeneratingInitially={state.isGenerating}
                onCandidatesUpdated={state.handleCandidatesUpdated}
                onGoToReview={() => state.setAppView('review')}
              />
            )}

            {state.appView === 'history' && (
              <History
                onNewExam={state.handleNewExam}
                onRestoreExam={() => {
                  state.handleNewExam();
                }}
              />
            )}

            {state.appView === 'review' && state.draft && (
              <Review
                spec={state.draft}
                onPublishSuccess={() => state.setAppView('history')}
              />
            )}

            {state.appView === 'project' && (
              <div className="p-4 sm:p-6 max-w-7xl mx-auto">
                <ProjectOverview />
              </div>
            )}

            {state.appView === 'debug' && (
              <JobProgress onGoToEditor={() => state.setAppView('paper')} />
            )}
          </ErrorBoundary>
        </main>

        <footer className="bg-white border-t border-slate-200/80 py-4 text-center text-xs text-slate-400 print:hidden mt-auto">
          <div className="max-w-7xl mx-auto px-4 flex flex-col sm:flex-row items-center justify-between gap-2">
            <span>知卷 · 智能试卷生成系统 (现代 AI 工作台)</span>
            <span>AI 原创候选 · 独立盲解 · 检查结果需教师复核</span>
          </div>
        </footer>
      </div>

      {/* 草稿版本冲突弹窗 */}
      {state.etagConflict && (
        <div role="alertdialog" aria-modal="true" className="fixed inset-0 z-50 flex items-center justify-center bg-slate-900/40 backdrop-blur-xs p-4">
          <div role="document" className="max-w-md w-full rounded-2xl bg-white p-6 shadow-2xl space-y-4 border border-slate-200">
            <h2 className="text-base font-bold text-slate-900">草稿版本冲突</h2>
            <p className="text-xs text-slate-600 leading-relaxed">{state.etagConflict}</p>
            <div className="flex gap-2 justify-end pt-2">
              <button
                type="button"
                onClick={() => state.setEtagConflict(null)}
                className="px-4 py-2 bg-slate-100 hover:bg-slate-200 text-slate-700 text-xs font-semibold rounded-xl transition cursor-pointer"
              >
                保留本地修改
              </button>
              <button
                type="button"
                onClick={state.handleReloadDraft}
                className="px-4 py-2 bg-indigo-600 hover:bg-indigo-700 text-white text-xs font-semibold rounded-xl transition cursor-pointer"
              >
                重载最新草稿
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
};

export const App: React.FC = () => {
  const view = new URLSearchParams(window.location.search).get('view');
  return view === null || view === 'workbench'
    ? <ErrorBoundary><ConversationalWorkbench /></ErrorBoundary> : <LegacyApp />;
};

export default App;
