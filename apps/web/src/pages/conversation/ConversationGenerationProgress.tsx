import { FileCheck, RefreshCw, Sparkles, XCircle } from 'lucide-react';
import { generationProgressState } from './generationProgressState';
import type { ConversationTask, ConversationWorkflow } from '../../types/conversation';

interface Props {
  workflow?: ConversationWorkflow | null;
  task?: ConversationTask | null;
  busy?: boolean;
  onRetry?: () => void;
}

export function ConversationGenerationProgress({ workflow, task, busy, onRetry }: Props) {
  const stage = workflow?.stage || task?.stage || 'planning';
  const state = generationProgressState(workflow, task);
  const isFailed = state === 'failed';
  const isReconciling = state === 'reconciling';
  const isCompleted = state === 'completed';
  const isPlanning = stage === 'planning';
  const isGenerating = stage === 'generating' || stage === 'generation';
  const isRendering = stage === 'rendering';

  const completedQuestions = task?.completed_questions;
  const totalQuestions = task?.total_questions;
  const percent = isCompleted ? 100 : totalQuestions && completedQuestions != null
    ? Math.round(completedQuestions / totalQuestions * 100) : null;

  if (['blocked', 'partial_failed', 'paused', 'cancelled', 'ready', 'awaiting_render'].includes(state)) {
    const titles: Record<string, string> = { blocked: task?.stage === 'planning' && task.status === 'COMPLETED'
      ? '蓝图规划已完成，出卷被版式与模板条件阻塞' : '出卷已阻塞，需先处理版式与模板绑定',
      awaiting_render: '题目已完成，正在等待成卷排版',
      partial_failed: '部分题目未完成，已完成结果已保留', paused: '出卷已暂停', cancelled: '出卷已取消',
      ready: task?.stage === 'planning' && task.status === 'COMPLETED' ? '蓝图规划已完成，尚未生成试卷' : '当前没有正在执行的出卷任务' };
    return <div role="status" className="my-3 rounded-xl border border-zinc-200 bg-zinc-50 p-4 text-xs text-zinc-700">
      <p className="font-semibold text-zinc-900">{titles[state]}</p>
      <p className="mt-2 whitespace-pre-wrap leading-relaxed">{workflow?.summary || task?.error || '请先核对当前条件与任务状态。'}</p>
      {state === 'blocked' && <p className="mt-2">试卷尚未生成。请先处理参考卷版式、原件和模板绑定，再继续出卷；此处不会重新规划或发起模型调用。</p>}
      {state === 'awaiting_render' && <p className="mt-2">尚未生成排版文件；请等待成卷排版任务状态，不要重复规划或生成题目。</p>}
      {state === 'partial_failed' && <p className="mt-2">如页面提供“重试失败题”，可在核对后保留已完成题继续处理。</p>}
    </div>;
  }

  if (isFailed || isReconciling) {
    return (
      <div className="anim-fade-in-up my-3 rounded-xl border border-zinc-200 bg-zinc-50 p-4 text-xs text-zinc-700">
        <div className="flex items-center justify-between">
          <div className="flex items-center gap-2 font-medium text-zinc-900">
            {isReconciling ? (
              <RefreshCw size={16} className="text-zinc-700 shrink-0" />
            ) : (
              <XCircle size={16} className="text-zinc-700 shrink-0" />
            )}
            <span>{isReconciling ? '生成调用结果等待对账' : '规划与出卷未完成（已安全保留原设定）'}</span>
          </div>
          {onRetry && !isReconciling && (
            <button
              type="button"
              disabled={busy}
              onClick={onRetry}
              className="flex items-center gap-1.5 rounded-lg bg-zinc-900 px-3 py-1.5 font-semibold text-white shadow-xs hover:bg-black disabled:opacity-50 transition-all"
            >
              <RefreshCw size={13} className={busy ? 'animate-spin' : ''} />
              <span>{isReconciling ? '重试生成' : '重新规划生成'}</span>
            </button>
          )}
        </div>
        <p className="mt-2 text-zinc-500 leading-relaxed">
          {workflow?.summary || task?.error || (isReconciling ? '生成调用结果尚未确定，请稍候刷新；不会自动重新提交。' : '生成调用未完成，请查看任务记录与失败说明。')}
        </p>
      </div>
    );
  }

  return (
    <div className="anim-fade-in-up my-3 overflow-hidden rounded-xl border border-zinc-200 bg-white p-4 text-xs shadow-xs">
      <div className="flex items-center justify-between">
        <div className="flex items-center gap-2">
          {isCompleted ? (
            <FileCheck size={16} className="text-zinc-900" />
          ) : (
            <Sparkles size={16} className="text-zinc-900 anim-breath" />
          )}
          <span className="font-semibold text-zinc-900">
            {isCompleted ? '学生试卷草稿已生成' : isRendering ? '正在生成整卷排版文档 (DOCX / PDF)...' : isGenerating ? `正在生成学生题面${totalQuestions != null && completedQuestions != null ? ` (${completedQuestions}/${totalQuestions} 问)` : ''}...` : 'AI 规划 Agent 正在设计整卷蓝图...'}
          </span>
        </div>
        <span className="rounded-full bg-zinc-100 px-2 py-0.5 text-[11px] font-medium text-zinc-700">
          {percent == null ? '处理中' : `${percent}%`}
        </span>
      </div>

      {workflow?.generation_mode === 'student_only' && <p className="mt-2 text-zinc-500">试卷草稿，答案未生成；盲解核验未执行，需教师复核。</p>}
      {/* 动画进度条 */}
      <div className="relative mt-3 h-2 w-full overflow-hidden rounded-full bg-zinc-100">
        <div
          className="h-full rounded-full bg-zinc-900 transition-all duration-500 ease-out"
          style={{ width: `${percent ?? 0}%` }}
        />
        {!isCompleted && <div className="anim-scan-line" />}
      </div>

      {/* 四阶段流转微动效 */}
      <div className="mt-3.5 grid grid-cols-4 gap-1.5 text-center text-[10px]">
        <div className="rounded-md bg-zinc-100 py-1 font-medium text-zinc-800">
          ✓ 1. 原卷结构
        </div>
        <div className={`rounded-md py-1 font-medium transition-all flex items-center justify-center gap-1 ${isPlanning ? 'bg-zinc-900 text-white anim-breath' : isGenerating || isRendering || isCompleted ? 'bg-zinc-100 text-zinc-800' : 'bg-zinc-50 text-zinc-400'}`}>
          {isPlanning && <span className="inline-block h-2 w-2 animate-spin rounded-full border border-white border-t-transparent shrink-0" />}
          <span>{isGenerating || isRendering || isCompleted ? '✓ ' : ''}2. 蓝图规划</span>
        </div>
        <div className={`rounded-md py-1 font-medium transition-all flex items-center justify-center gap-1 ${isGenerating ? 'bg-zinc-900 text-white anim-breath' : isRendering || isCompleted ? 'bg-zinc-100 text-zinc-800' : 'bg-zinc-50 text-zinc-400'}`}>
          {isGenerating && <span className="inline-block h-2 w-2 animate-spin rounded-full border border-white border-t-transparent shrink-0" />}
          <span>{isRendering || isCompleted ? '✓ ' : ''}3. 逐题出卷</span>
        </div>
        <div className={`rounded-md py-1 font-medium transition-all flex items-center justify-center gap-1 ${isRendering ? 'bg-zinc-900 text-white anim-breath' : isCompleted ? 'bg-zinc-100 text-zinc-800' : 'bg-zinc-50 text-zinc-400'}`}>
          {isRendering && <span className="inline-block h-2 w-2 animate-spin rounded-full border border-white border-t-transparent shrink-0" />}
          <span>{isCompleted ? '✓ ' : ''}4. 成卷排版</span>
        </div>
      </div>
    </div>
  );
}
