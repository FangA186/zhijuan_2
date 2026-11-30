import type { WorkbenchSnapshot } from '../../types/conversation';
import { ExecutionRuntimeNotice } from './ExecutionRuntimeNotice';
import { ProcessingStages } from './ProcessingStages';
import { ConversationAnalysisProgress } from './ConversationAnalysisProgress';

/** Status panel: staged processing, task error and the server-side analysis progress. */
export function WorkbenchRailStatus({ snapshot }: { snapshot: WorkbenchSnapshot | null }) {
  return <div className="space-y-2 py-2">
    <ExecutionRuntimeNotice snapshot={snapshot} />
    <ProcessingStages snapshot={snapshot} />
    <div className="px-3"><ConversationAnalysisProgress snapshot={snapshot} /></div>
    {snapshot?.task?.status === 'FAILED' && snapshot.task.error &&
      <div role="alert" className="border-b border-amber-200 bg-amber-50 px-4 py-3 text-sm text-amber-900">
        {snapshot.task.error}
      </div>}
  </div>;
}
