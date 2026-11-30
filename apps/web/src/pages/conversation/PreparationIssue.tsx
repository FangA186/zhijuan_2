import { AlertCircle, RefreshCw } from 'lucide-react';
import type { useConversation } from './useConversation';
import { preparationState } from './preparationState';

export function PreparationIssue({ state, onDetails, onSubmitted, onRetryUnderstanding, onManualContinue }: {
  state: ReturnType<typeof useConversation>; onDetails: () => void; onSubmitted: () => void;
  onRetryUnderstanding: () => void; onManualContinue: (ignoredFileIds: string[]) => void;
}) {
  const snapshot = state.snapshot!, task = snapshot.task;
  const status = preparationState(snapshot);
  const offline = status.pending && snapshot.execution_runtime?.ready === false;
  const unknown = task?.status === 'RECONCILING';
  const partialUnreadable = snapshot.material_understanding?.status === 'PARTIAL' && status.unreadableFiles.length > 0;
  if (!status.unsuccessful && !offline && !unknown && !state.error && !partialUnreadable) return null;
  const materialError = snapshot.material_understanding?.error;
  const message = state.error || materialError?.message || (offline ? snapshot.execution_runtime?.message
    : unknown ? '结果待核对，不会自动重发任务。'
    : partialUnreadable ? '部分附件未能读取，可忽略后继续或替换文件。'
    : task?.failure?.summary || task?.error || status.reason);
  const retry = task?.kind === 'template_parse' && task.status === 'FAILED' && task.failure?.recovery !== 'replace_source';
  const understandingFailed = snapshot.material_understanding?.status === 'FAILED' || (snapshot.material_understanding?.stale && snapshot.material_understanding.status!=='PENDING' && !status.pending);
  return <div className="wb-preparation-issue" role="alert"><AlertCircle size={18} aria-hidden="true"/>
    <div><p>{message}</p>{task?.failure?.action && <small>{task.failure.action}</small>}
      <div className="wb-issue-actions"><button type="button" disabled={state.busy} onClick={() => void state.load()}><RefreshCw size={13}/>重新读取</button>
        <button type="button" onClick={onDetails}>查看记录</button>
        {understandingFailed && <button type="button" disabled={state.role !== 'teacher' || state.busy} onClick={onRetryUnderstanding}>重试理解材料</button>}
        {(status.canManualContinue || partialUnreadable) && state.role === 'teacher' && <button type="button" disabled={state.busy}
          onClick={() => onManualContinue(status.unreadableFiles)}>{status.unreadableFiles.length ? '忽略异常附件并手动继续' : '手动填写设置'}</button>}
        {retry && <button type="button" disabled={state.role !== 'teacher' || state.busy} title="使用原件重新解析，可能调用 AI"
          onClick={() => void state.retryUpload().then(accepted => { if (accepted) onSubmitted(); })}>重试解析</button>}
      </div>
    </div>
  </div>;
}
