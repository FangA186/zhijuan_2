import { createPortal } from 'react-dom';
import { useRef } from 'react';
import { AtSign, Paperclip, Send, Trash2, X } from 'lucide-react';
import type { useConversation } from './useConversation';
import type { FileMentionEditorHandle } from './fileMentionTypes';
import { FileMentionEditor } from './FileMentionEditor';
import { FileTypeIcon } from './FileTypeIcon';
import { WorkbenchSelect } from '../../components/WorkbenchSelect';
import { formatFileSize } from '../../lib/fileSize';
import { mentionOptions, pendingFileKeys } from './fileMentionOptions';

import { stageAttachmentBytes } from './pendingAttachmentBytes';

type State = ReturnType<typeof useConversation>;

export function ConversationComposer({ state, brief = false, minimal=false, supplementaryAttachments=false, processing=false, onSent, submitLabel, footer, formId, hideEmpty=false }: { state: State; brief?: boolean; minimal?: boolean; supplementaryAttachments?: boolean; processing?: boolean; onSent?:()=>void; submitLabel?:string; footer?:HTMLElement|null; formId?:string;hideEmpty?:boolean }) {
  const { snapshot, text, setText, files, setFiles, busy } = state;
  const editor = useRef<FileMentionEditorHandle>(null), input = useRef<HTMLInputElement>(null);
  const keyForFile = useRef(pendingFileKeys());
  const capabilities = snapshot?.capabilities;
  const teacher = state.role === 'teacher';
  const reason = processing ? '请等待材料处理完成' : !teacher ? '当前角色为只读视图' : busy ? '等待本次请求结果' : capabilities?.reason || (!snapshot ? '请先创建或读取会话' : '当前权限或业务状态不允许此操作');
  const canSend = teacher && (files.length > 0 ? capabilities?.can_upload : capabilities?.can_message);
  const disabled = processing || !teacher || busy || !(capabilities?.can_upload || capabilities?.can_message);
  const purposeReason = state.uploadPurposeReason;
  const runtimeReason = snapshot?.execution_runtime?.ready === false && !(snapshot.workflow_mode==='draft_first_v1'&&!files.length) ? snapshot.execution_runtime.message : '';
  const sendDisabled = Boolean(purposeReason || runtimeReason) || processing || busy || !canSend || (!files.length && !text.trim()) || text.length > 8000;
  const options = mentionOptions(snapshot?.session_id || '', snapshot?.exam_id || '', files, snapshot?.files || [], keyForFile.current);
  const addFiles = () => { if (teacher && !busy && !processing && capabilities?.can_upload) input.current?.click(); };
  const appendFiles = (incoming: File[]) => {
    if (processing || !teacher || busy || !capabilities?.can_upload) return;
    stageAttachmentBytes(files, incoming);
    if (supplementaryAttachments) incoming.forEach(state.markWebSupplement);
    setFiles(previous => [...previous, ...incoming]);
  };
  const submit = () => {
    if (sendDisabled || editor.current?.isComposing()) return;
    const draft = editor.current?.getDraft();
    if (!draft || draft.text.length > 8000) return;
    void state.send(draft.text, draft.refs).then(success=>{if(success)onSent?.();});
  };

  const submitControl = (<button type="submit" form={formId} disabled={sendDisabled}
            title={runtimeReason || purposeReason || (processing || busy || !canSend ? reason : sendDisabled ? '请输入内容或添加附件' : '发送')}
            className="flex items-center gap-1.5 rounded-xl bg-zinc-900 px-4 py-2 text-xs font-semibold text-white shadow-xs hover:bg-black disabled:cursor-not-allowed disabled:opacity-30 transition-all">
            {busy ? <span aria-hidden className="h-3.5 w-3.5 animate-spin rounded-full border-2 border-white/40 border-t-white" /> : <Send size={13} />}
            <span>{state.sending ? '正在发送…' : busy ? '处理中…' : submitLabel || '发送'}</span>
          </button>);

  return (
    <div className="relative z-20 max-h-[55dvh] shrink-0 border-t border-zinc-200 bg-white p-3 sm:p-4">
      {files.length > 0 && (
        <details className="wb-attachment-details mb-2.5" open={!minimal || undefined}><summary>待发送附件 · {files.length}</summary><div className="max-h-[24dvh] space-y-1.5 overflow-y-auto">
          {files.map((file, index) => (
            <div key={keyForFile.current(file)} className="flex items-center justify-between gap-2 rounded-lg border border-zinc-200 bg-zinc-50 px-3 py-1.5 text-xs text-zinc-800">
              <span className="flex min-w-0 items-center gap-2"><FileTypeIcon name={file.name} mediaType={file.type} />
                <span className="truncate">{file.name} · {formatFileSize(file.size)}</span></span>
              <WorkbenchSelect ariaLabel={`附件用途 ${file.name}`} value={state.uploadPurposeForFile(file)} compact
                disabled={processing || !teacher || busy || !capabilities?.can_upload} className="w-28 shrink-0"
                options={[{ value: 'template', label: '参考卷' }, { value: 'supplementary', label: '补充资料' }]}
                onChange={value => state.setUploadPurpose(file, value as 'template' | 'supplementary')} />
              <button type="button" aria-label={`移除附件 ${file.name}`} disabled={processing || !teacher || busy} onClick={() => setFiles(files.filter((_, i) => i !== index))} className="text-zinc-400 hover:text-zinc-700">
                <X size={14} />
              </button>
            </div>
          ))}
          <p className="text-[11px] text-zinc-400">参考卷用于提取结构；补充资料用于范围与要求。</p>
        </div></details>
      )}

      {brief && state.error && <p role="alert" className="mb-2 text-sm text-red-700">{state.error}</p>}
      {runtimeReason && <p role="status" className="mb-2 text-xs text-amber-700">{runtimeReason}</p>}
      {purposeReason && <p role="status" className="mb-2 text-xs text-amber-700">{purposeReason}</p>}
      <form id={formId} onSubmit={event => { event.preventDefault(); submit(); }}
        className="rounded-2xl border border-zinc-200 bg-zinc-50/70 p-3 transition-all focus-within:border-zinc-900 focus-within:bg-white focus-within:ring-1 focus-within:ring-zinc-900">
        <FileMentionEditor sessionId={snapshot?.session_id} key={snapshot?.session_id || 'unloaded'} ref={editor} text={text} onChange={setText}
          options={options} files={files} disabled={disabled} canUpload={teacher && !busy && Boolean(capabilities?.can_upload)} onAdd={addFiles}
          onFiles={appendFiles} />
        <div className="flex items-center justify-between gap-3 pt-1">
          <div className="flex min-w-0 items-center gap-1">
            <label className={`flex items-center gap-1.5 rounded-lg px-2.5 py-1 text-xs transition-colors ${!teacher || busy || !capabilities?.can_upload ? 'text-zinc-400' : 'cursor-pointer text-zinc-600 hover:bg-zinc-100 hover:text-zinc-900'}`}
              title={!teacher || !capabilities?.can_upload ? reason : '选择 PDF / DOC / DOCX / 图片，单个最大 50 MB'}>
              <Paperclip size={16} /><span className={minimal ? 'sr-only' : ''}>{brief ? '添加附件' : '添加参考卷'}</span>
              <input ref={input} type="file" aria-label={supplementaryAttachments ? "添加补充附件" : "添加参考卷附件"} multiple accept=".pdf,.doc,.docx,.png,.jpg,.jpeg"
                className="sr-only" disabled={processing || !teacher || busy || !capabilities?.can_upload}
                onChange={event => { appendFiles(Array.from(event.target.files || [])); event.target.value = ''; }} />
            </label>
            <button type="button" aria-label="引用文件" title={disabled ? reason : '引用待发送或本会话已上传的文件'} disabled={disabled}
              onMouseDown={event => event.preventDefault()} onClick={() => editor.current?.openMenu()}
              className="rounded-lg p-1.5 text-zinc-600 hover:bg-zinc-100 disabled:opacity-40"><AtSign size={16} /></button>
            <button type="button" aria-label="清空待发送的附件和文字" title={files.length || text ? '清空待发送的附件和文字' : '当前没有待发送的附件或文字'} disabled={processing || busy || (!files.length && !text)}
              onMouseDown={event => event.preventDefault()} onClick={() => { setFiles([]); setText(''); }}
              className="rounded-lg p-1.5 text-zinc-500 hover:bg-zinc-100 disabled:opacity-30"><Trash2 size={16} /></button>
          </div>
          {!footer && !hideEmpty && submitControl}
        </div>
      </form>
      {footer && !hideEmpty && createPortal(submitControl,footer)}
      {!minimal && <p className="mt-2 text-center text-[10px] leading-4 text-zinc-400">模型回复需经服务端校验执行。题目正确性与审核结果以可信检查和教师复核为准。</p>}
    </div>
  );
}
