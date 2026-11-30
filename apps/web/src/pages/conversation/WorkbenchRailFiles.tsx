import type { WorkbenchSnapshot } from '../../types/conversation';
import { ConversationFileCapsule } from './ConversationFileCapsule';
import { NativeFileRetryAction } from './NativeFileRetryAction';
import { NativeLayoutStatus } from './NativeLayoutStatus';
import { ReferenceLayoutCard } from './ReferenceLayoutCard';
import type { LayoutActions } from './WorkbenchRail';

/** Files panel: generated artefacts, reference layout and local file rebuild. */
export function WorkbenchRailFiles({ snapshot, busy, state, layout }: {
  snapshot: WorkbenchSnapshot | null; busy?: boolean; state: any; layout: LayoutActions;
}) {
  if (!snapshot) return <p className="p-4 text-xs text-zinc-500">尚未读取到会话文件。</p>;
  const files = snapshot.files.filter(file => file.kind !== 'original');
  const active = ['QUEUED', 'RUNNING', 'RECONCILING'].includes(snapshot.task?.status || '');
  return <div className="space-y-3 p-3 text-xs">
    <section aria-label="模板与排版文件">
      <h3 className="font-semibold text-zinc-900">模板与排版文件</h3>
      {files.length === 0
        ? <p className="mt-1 leading-5 text-zinc-500">尚未生成文件。原卷解析、版式锁定与成卷文件都会出现在这里。</p>
        : <div className="mt-1 space-y-1.5">{files.map(file =>
          <ConversationFileCapsule key={file.id} file={file} snapshot={snapshot} />)}</div>}
    </section>
    <NativeFileRetryAction snapshot={snapshot} busy={Boolean(busy)} role={state.role}
      onReload={() => state.load()} />
    {snapshot.native_layout && <NativeLayoutStatus snapshot={snapshot} onReload={() => void state.load()} />}
    {!snapshot.native_layout && !active && (Boolean(snapshot.workflow?.confirmed_template)
      || ['in_progress', 'completed'].includes(snapshot.guidance?.stage || '')) && <ReferenceLayoutCard snapshot={snapshot} busy={Boolean(busy)}
      onPrepare={layout.prepare} onRender={layout.render} onAdaptOverflow={layout.adaptOverflow} />}
  </div>;
}
