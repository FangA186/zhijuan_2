import { validationStatus } from '../lib/validationPresentation';
import React, { useState, useEffect } from 'react';
import { Activity, Edit3, Eye, Printer, Download } from 'lucide-react';
import { ExamSpec } from '../types/spec';
import { GeneratedCandidate } from '../types/candidate';
import { api } from '../lib/api';
import type { ValidationRecord } from '../types/validation';
import { WorkbenchProgressView } from './exam-paper/WorkbenchProgressView';
import { terminalNotice } from './job-progress/jobProgressHelpers';
import { useExamPaperStream } from './exam-paper/useExamPaperStream';
import { ExamPaperPrintView } from './exam-paper/ExamPaperPrintView';
import { ExamEditor } from './ExamEditor';
import { candidateHasAssets } from '../components/exportSupport';
import { attemptIsolatedPrint } from '../lib/printIsolation';

interface ExamPaperWorkbenchProps {
  spec: ExamSpec;
  candidates: GeneratedCandidate[];
  isGeneratingInitially?: boolean;
  onCandidatesUpdated?: (candidates: GeneratedCandidate[]) => void;
  onGoToReview?: () => void;
}

export const ExamPaperWorkbench: React.FC<ExamPaperWorkbenchProps> = ({
  spec,
  candidates: initialCandidates,
  isGeneratingInitially = false,
  onCandidatesUpdated,
  onGoToReview,
}) => {
  const [candidates, setCandidates] = useState<GeneratedCandidate[]>(initialCandidates);
  const [isGenerating, setIsGenerating] = useState(isGeneratingInitially);
  const [subView, setSubView] = useState<'progress' | 'edit' | 'preview'>(
    isGeneratingInitially ? 'progress' : 'preview'
  );
  const [printMode, setPrintMode] = useState<'student' | 'teacher'>('student');
  const [isExportOpen, setIsExportOpen] = useState(false);
  const [validation, setValidation] = useState<Record<string, ValidationRecord>>({});
  const [paperTitle, setPaperTitle] = useState(spec.title);
  const [printError, setPrintError] = useState('');

  useEffect(() => { setCandidates(initialCandidates); }, [initialCandidates]);
  useEffect(() => { setIsGenerating(isGeneratingInitially); }, [isGeneratingInitially]);

  const stream = useExamPaperStream({ isGenerating, setCandidates, setIsGenerating, onCandidatesUpdated });
  const { jobSlots, activeSlotId, currentThinking, tokensUsed, usageStatus, estimatedCost, jobStatus, streamError, setStreamError, connState, recentLogs, generationProgress } = stream;

  useEffect(() => {
    if (isGenerating || candidates.length === 0) return;
    let cancelled = false;
    api.getValidationRecords()
      .then(records => { if (!cancelled) setValidation(records); })
      .catch(() => { if (!cancelled) setValidation({}); });
    return () => { cancelled = true; };
  }, [isGenerating, candidates]);

  const notice = terminalNotice(jobStatus);
  const exportBlockedReason = jobStatus !== 'COMPLETED'
    ? '当前命题任务未完整完成，仅可预览已有题目，不能打印或导出成卷。' : undefined;
  const printBlockedReason = exportBlockedReason || (candidates.some(candidateHasAssets)
    ? '含图试卷暂不支持浏览器打印 / PDF，已禁用打印以避免丢图。' : undefined);
  const handlePrint = () => {
    setPrintError('');
    void attemptIsolatedPrint('[data-exam-print-root="paper"]', { title: paperTitle, paperSize: 'A4', fontSizePt: 11 }, printBlockedReason)
      .then(setPrintError);
  };

  const checkLabel = (localId: string): string => {
    const status = validationStatus(validation[localId]);
    if (status === 'FAIL') return '检查失败';
    if (status === 'REVIEW') return '待教师复核';
    if (status === 'PASS') return '服务端检查 PASS，仍需教师复核';
    return '检查状态未知';
  };

  const refreshCandidates = async (saved?: GeneratedCandidate) => {
    const fresh = saved ? candidates.map(candidate => candidate.public.local_id === saved.public.local_id ? saved : candidate) : await api.getCandidates();
    setCandidates(fresh);
    onCandidatesUpdated?.(fresh);
  };
  const handleViewCurrentPaper = async () => {
    try { await refreshCandidates(); } catch {}
    if (['COMPLETED', 'PARTIAL_FAILED'].includes(jobStatus)) {
      setIsGenerating(false);
      setSubView('preview');
    }
  };

  const singleChoiceQuestions = candidates.filter((c) => c.public.kind === 'single_choice');
  const multipleChoiceQuestions = candidates.filter((c) => c.public.kind === 'multiple_choice');
  const fillBlankQuestions = candidates.filter((c) => c.public.kind === 'fill_blank');
  const solutionQuestions = candidates.filter((c) => c.public.kind === 'solution' || c.public.kind === 'essay');

  const singleChoiceTotal = singleChoiceQuestions.reduce((sum, q) => sum + (q.public.score_x100 || 500) / 100, 0);
  const multipleChoiceTotal = multipleChoiceQuestions.reduce((sum, q) => sum + (q.public.score_x100 || 500) / 100, 0);
  const fillBlankTotal = fillBlankQuestions.reduce((sum, q) => sum + (q.public.score_x100 || 500) / 100, 0);
  const solutionTotal = solutionQuestions.reduce((sum, q) => sum + (q.public.score_x100 || 1200) / 100, 0);

  const totalScore = (spec.total_score_x100 / 100).toFixed(0);
  const sectionProps = {
    multipleChoicePartialScoreX100: spec.multiple_choice_partial_score_x100,
    singleChoiceQuestions, multipleChoiceQuestions, fillBlankQuestions, solutionQuestions,
    singleChoiceTotal, multipleChoiceTotal, fillBlankTotal, solutionTotal,
    viewMode: printMode, checkLabel, getSafeAnswerText: () => '',
  };

  return (
    <div className="space-y-4 pb-12 animate-in fade-in duration-200">
      {/* 顶部二级分段控制器 */}
      <div className="bg-white border-b border-slate-200 px-4 sm:px-6 py-2.5 flex items-center justify-between flex-wrap gap-2 sticky top-16 z-10 shadow-2xs">
        <div className="flex items-center bg-slate-100 p-1 rounded-xl text-xs font-medium">
          <button
            type="button"
            onClick={() => setSubView('progress')}
            className={`px-3 py-1.5 rounded-lg flex items-center gap-1.5 transition cursor-pointer ${
              subView === 'progress' ? 'bg-white shadow-2xs text-indigo-700 font-bold' : 'text-slate-600 hover:text-slate-900'
            }`}
          >
            <Activity className="w-3.5 h-3.5" />
            <span>生成进度与监控</span>
            {isGenerating && <span className="w-1.5 h-1.5 rounded-full bg-indigo-600 animate-ping" />}
          </button>
          <button
            type="button"
            onClick={() => setSubView('edit')}
            className={`px-3 py-1.5 rounded-lg flex items-center gap-1.5 transition cursor-pointer ${
              subView === 'edit' ? 'bg-white shadow-2xs text-indigo-700 font-bold' : 'text-slate-600 hover:text-slate-900'
            }`}
          >
            <Edit3 className="w-3.5 h-3.5" />
            <span>题目编辑与微调</span>
          </button>
          <button
            type="button"
            onClick={() => setSubView('preview')}
            className={`px-3 py-1.5 rounded-lg flex items-center gap-1.5 transition cursor-pointer ${
              subView === 'preview' ? 'bg-white shadow-2xs text-indigo-700 font-bold' : 'text-slate-600 hover:text-slate-900'
            }`}
          >
            <Eye className="w-3.5 h-3.5" />
            <span>白纸排版与预览</span>
          </button>
        </div>

        {subView === 'preview' && (
          <div className="flex items-center gap-2">
            <button
              type="button"
              onClick={() => setIsExportOpen(true)}
              className="px-3 py-1.5 bg-indigo-50 hover:bg-indigo-100 text-indigo-700 font-semibold text-xs rounded-xl border border-indigo-200 flex items-center gap-1.5 transition cursor-pointer"
            >
              <Download className="w-3.5 h-3.5" />
              <span>导出试卷</span>
            </button>
            <button
              type="button"
              onClick={handlePrint}
              disabled={Boolean(printBlockedReason)} title={printBlockedReason}
              className="px-3 py-1.5 bg-indigo-600 hover:bg-indigo-700 text-white font-semibold text-xs rounded-xl shadow-xs transition flex items-center gap-1.5 cursor-pointer"
            >
              <Printer className="w-3.5 h-3.5" />
              <span>打印试卷</span>
            </button>
          </div>
        )}
      </div>

      {notice && <div role="status" className={`mx-4 rounded-xl p-3 text-sm ${notice.tone}`}>{notice.text}</div>}
      {printError && <p role="alert" className="mx-4 rounded-lg bg-rose-50 p-3 text-sm text-rose-700">{printError}</p>}

      {/* 视图呈现 */}
      {subView === 'progress' && (
        <WorkbenchProgressView
          jobId={stream.jobId} jobStatus={jobStatus} connState={connState}
          tokensUsed={tokensUsed} usageStatus={usageStatus} estimatedCost={estimatedCost}
          onViewPaper={handleViewCurrentPaper} streamError={streamError}
          onRetry={() => { setStreamError('正在重新读取任务状态…'); window.location.reload(); }}
          progress={generationProgress} jobSlots={jobSlots} activeSlotId={activeSlotId}
          currentThinking={currentThinking} recentLogs={recentLogs}
        />
      )}

      {subView === 'edit' && (
        <ExamEditor spec={spec} onGoToReview={onGoToReview || (() => {})} onSaved={refreshCandidates} />
      )}

      {subView === 'preview' && (
        <ExamPaperPrintView
          spec={spec} candidates={candidates} viewMode={printMode} onViewModeChange={setPrintMode}
          onPrint={handlePrint} paperTitle={paperTitle} onPaperTitleChange={setPaperTitle}
          totalScore={totalScore} isExportOpen={isExportOpen} onExportOpenChange={setIsExportOpen}
          sectionProps={sectionProps}
          exportBlockedReason={exportBlockedReason} printBlockedReason={printBlockedReason}
        />
      )}

    </div>
  );
};
export default ExamPaperWorkbench;
