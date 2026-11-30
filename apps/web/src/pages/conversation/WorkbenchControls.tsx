import { useState } from 'react';
import type { WorkbenchSnapshot } from '../../types/conversation';
import type { RevisionFile } from '../../types/workbenchControls';
import { WorkbenchSelect } from '../../components/WorkbenchSelect';
import { controlRequest, readMaterial } from './controlRequest';

const button = 'rounded-lg border border-zinc-300 bg-white px-3 py-1.5 text-xs disabled:cursor-not-allowed disabled:opacity-40';
export function WorkbenchControls({ snapshot, busy, role, onReload }: {
  snapshot: WorkbenchSnapshot | null; busy: boolean; role: string; onReload: () => Promise<unknown>;
}) {
  const [sending, setSending] = useState(false), [error, setError] = useState('');
  const [draft, setDraft] = useState<{ version: number; message_id: string; text: string; files: RevisionFile[] } | null>(null);
  if (!snapshot?.controls) return null;
  const control = snapshot.controls, messages = snapshot.messages.filter(m => m.role === 'user');
  const originals = snapshot.files.filter(f => f.kind === 'original' && f.status === 'READY');
  const disabled = busy || sending || role !== 'teacher';
  async function perform(path: string, body?: unknown, version = snapshot!.version) {
    if (disabled) return;
    setSending(true); setError('');
    try { await controlRequest({ session_id: snapshot!.session_id, version }, path, body); await onReload(); setDraft(null); }
    catch (cause) { setError(cause instanceof Error ? cause.message : '请求结果待核对，请重新读取，不要重复发起生成。'); }
    finally { setSending(false); }
  }
  function edit(id: string) {
    const message = messages.find(m => m.id === id);
    if (!message) return;
    const saved = control.revision?.message_id === id ? control.revision : null;
    const ids = new Set((message.attachments || []).map(f => f.asset_id));
    setDraft({ version: snapshot!.version, message_id: id, text: saved?.text ?? message.text,
      files: saved?.files || originals.filter(f => ids.has(f.id)).map(f => ({ id: f.id,
        purpose: f.source_purpose || 'template', material_text: '' })) });
    setError('');
  }
  function updateFile(index: number, changes: Partial<RevisionFile>) {
    setDraft(previous => previous && ({ ...previous, files: previous.files.map((f, i) => i === index ? { ...f, ...changes } : f) }));
  }
  return <section aria-label="任务中断与材料编辑" className="shrink-0 border-b border-zinc-200 bg-zinc-50 px-4 py-3 text-xs leading-6">
    <div className="flex flex-wrap items-center gap-2">
      <button type="button" className={button} disabled={disabled || !control.can_interrupt}
        title={role !== 'teacher' ? '请使用教师视图操作' : control.interrupt_reason || '停止后续处理，已发生费用和已完成内容保留'}
        onClick={() => void perform('interrupt')}>中断当前任务</button>
      {control.pending && <button type="button" className={button} disabled={disabled}
        onClick={() => void perform('interrupt/reconcile')}>核对中断结果（不重发）</button>}
      <button type="button" className={button} disabled={disabled || !control.can_edit || !messages.length}
        title={control.edit_reason || '修改已提交的文字和附件用途，保存时不调用模型'}
        onClick={() => edit(messages[messages.length - 1].id)}>编辑要求与材料</button>
    </div>
    {control.pending && <p role="status" className="mt-1 text-amber-800">中断已请求，等待上游终态确认；原内容和费用保留，尚不能编辑。</p>}
    {!control.can_edit && control.edit_reason && <p className="mt-1 text-zinc-500">{control.edit_reason}</p>}
    {control.interruption && !control.pending && <p role="status">中断已确认，已完成内容保留。可编辑要求后重新确认。</p>}
    {control.revision?.status === 'DRAFT' && !draft && <div className="mt-2 space-y-1">
      <p>修改已保存，旧结构、蓝图确认及下载文件已失效。尚未调用模型。</p>
      <p>继续将按修改后的模板重新解析；已有运行和费用记录保留。</p>
      <button type="button" className={button} disabled={disabled || !control.can_edit || snapshot.execution_runtime?.ready === false}
        title={snapshot.execution_runtime?.ready === false ? snapshot.execution_runtime.message : '确认后建立新解析任务'}
        onClick={() => void perform('input-revisions/apply', { revision_id: control.revision!.id, authorize_model: true })}>
        确认修改并重新解析（调用模型）</button>
    </div>}
    {draft && <form aria-label="编辑已提交材料" className="mt-2 max-h-[55dvh] space-y-2 overflow-y-auto"
      onSubmit={event => { event.preventDefault(); void perform('input-revisions', { message_id: draft.message_id,
        text: draft.text, files: draft.files.map(f => ({ ...f, material_text: f.purpose === 'template' ? '' : f.material_text })) }, draft.version); }}>
      <label className="block">选择要编辑的要求
        <WorkbenchSelect ariaLabel="选择要编辑的要求" value={draft.message_id} disabled={disabled} compact
          options={messages.map((m, i) => ({ value: m.id, label: `第${i + 1}条：${m.text.slice(0, 45) || '附件要求'}` }))}
          onChange={edit} /></label>
      <label className="block">命题要求<textarea aria-label="修订命题要求" maxLength={8000} rows={3} disabled={disabled}
        className="block w-full rounded border p-2" value={draft.text} onChange={e => setDraft({ ...draft, text: e.target.value })} /></label>
      <details><summary>查看编辑前原文</summary><p className="whitespace-pre-wrap">{messages.find(m => m.id === draft.message_id)?.original_text
        ?? messages.find(m => m.id === draft.message_id)?.text}</p></details>
      {draft.files.map((file, index) => <div key={file.id} className="space-y-1 rounded border p-2">
        <p className="break-all">{originals.find(f => f.id === file.id)?.name || file.id}</p>
        <WorkbenchSelect ariaLabel={`修订附件用途 ${originals.find(f => f.id === file.id)?.name}`} disabled={disabled} value={file.purpose} compact
          options={[{ value: 'template', label: '参考模板' }, { value: 'supplementary', label: '补充资料' }]}
          onChange={value => updateFile(index, { purpose: value as RevisionFile['purpose'] })} />
        {file.purpose === 'template' && file.material_text && <p>参考模板将使用原件，不应用补充资料文字修订；切回补充资料可继续编辑。</p>}
        {file.purpose === 'supplementary' && <>
          <button type="button" className={button} disabled={disabled} onClick={async () => {
            setSending(true); setError('');
            try { const value = await readMaterial(snapshot.session_id, file.id); updateFile(index, { material_text: value.text });
              if (value.truncated) setError('原材料较长，只读取可编辑范围；请核对修订内容。'); }
            catch (cause) { setError(cause instanceof Error ? cause.message : '读取材料失败'); }
            finally { setSending(false); }
          }}>读取已解析材料文字</button>
          <textarea aria-label={`修订材料文字 ${originals.find(f => f.id === file.id)?.name}`} placeholder="可填写材料文字修订；留空沿用原件。"
            maxLength={8000} rows={3} disabled={disabled} className="block w-full rounded border p-2" value={file.material_text}
            onChange={e => updateFile(index, { material_text: e.target.value })} />
        </>}
      </div>)}
      <p>需选择一份DOCX/PDF或一组图片作为参考模板。原件保留；保存修改不调用模型，继续处理前须确认。</p>
      <div className="flex flex-wrap gap-2"><button type="submit" disabled={disabled} className={button}>保存修改（不调用模型）</button>
        <button type="button" disabled={sending} className={button} onClick={() => { setDraft(null); setError(''); }}>取消编辑</button></div>
    </form>}
    {error && <p role="alert" className="mt-1 text-rose-700">{error}</p>}
  </section>;
}
