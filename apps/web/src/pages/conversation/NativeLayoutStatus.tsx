import { useState } from 'react';
import { api } from '../../lib/api';
import type { WorkbenchSnapshot } from '../../types/conversation';

export function NativeLayoutStatus({ snapshot, onReload }: { snapshot: WorkbenchSnapshot; onReload: () => void }) {
  const [pending, setPending] = useState(false);
  const [error, setError] = useState('');
  const layout = snapshot.native_layout;
  if (layout?.status !== 'DRAFT_ONLY_READY') return null;
  const generated = snapshot.workflow?.stage === 'completed' && snapshot.files.some(file => file.current_native_draft);
  const unresolved = snapshot.structure?.unresolved?.some(item => item.field.startsWith('native_binding_proposal.bindings.'));
  const active = ['QUEUED', 'RUNNING', 'RECONCILING', 'CANCEL_REQUESTED'].includes(snapshot.task?.status || '');
  async function bind() {
    if (!layout?.source_sha256 || !layout.manifest_digest) return;
    setPending(true); setError('');
    try {
      await api.bindWorkbenchNativeMetadata(snapshot.session_id, snapshot.version, layout.source_sha256, layout.manifest_digest);
      onReload();
    } catch (cause) { setError(cause instanceof Error ? cause.message : '标题绑定未保存，请刷新核对'); }
    finally { setPending(false); }
  }
  return (
    <section aria-label="原生学生卷草稿状态" className="rounded-xl border border-zinc-200 bg-zinc-50 p-3 text-xs leading-6 text-zinc-700">
      <p className="font-semibold text-zinc-900">{generated ? '学生卷草稿已生成，题目与版式待复核' : '原生模板已就绪，可继续生成学生卷草稿'}</p>
      <p>{generated ? '可使用上方预览和下载查看本次学生卷。答案未生成，盲解与答案核验未执行。' : '确认命题要求后可继续出卷。学生卷流程不生成答案，盲解与答案核验未执行。'}</p>
      <p>题目和版式仍需教师复核，尚未获得发布批准。</p>
      {unresolved && layout.source_sha256 && layout.manifest_digest && <button type="button" onClick={bind}
        disabled={pending || active} className="rounded border border-zinc-300 bg-white px-3 py-1 disabled:opacity-50"
        title={active ? '当前任务执行期间不能修改标题绑定' : '按已保存年级与学科核对原卷合并标题'}>
        {pending ? '正在核对标题…' : '补齐标题信息绑定'}
      </button>}
      {error && <p role="alert" className="text-red-700">{error}</p>}
    </section>
  );
}
