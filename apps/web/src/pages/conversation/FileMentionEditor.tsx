import { forwardRef, useEffect, useId, useImperativeHandle } from 'react';
import type { FileMentionEditorHandle, FileMentionOption } from './fileMentionTypes';
import { useFileMentions } from './useFileMentions';
import { FileMentionPopup } from './FileMentionPopup';

export const FileMentionEditor = forwardRef<FileMentionEditorHandle, {
  sessionId?: string; text: string; onChange: (text: string) => void; options: FileMentionOption[]; files: File[];
  disabled: boolean; canUpload: boolean; onAdd: () => void; onFiles: (files: File[]) => void;
}>(function FileMentionEditor(props, ref) {
  const state = useFileMentions(props), id = useId();
  useEffect(() => {
    if (state.trigger) document.getElementById(`${id}-${state.selected}`)?.scrollIntoView({ block: 'nearest' });
  }, [state.trigger, state.selected, id]);
  useImperativeHandle(ref, () => ({ getDraft: state.draft, openMenu: state.openMenu,
    focus: () => state.root.current?.focus(), isComposing: state.isComposing }));
  return <div className="relative">
    {state.trigger && <FileMentionPopup id={id} items={state.visible} selected={state.selected}
      choose={state.choose} canUpload={props.canUpload} onAdd={props.onAdd} onKeyDown={state.onKeyDown} />}
    <div ref={state.root} role="textbox" aria-label="输入命题或修改指令" aria-multiline="true"
      aria-haspopup="listbox" aria-expanded={Boolean(state.trigger)} aria-controls={state.trigger ? id : undefined}
      aria-activedescendant={state.trigger && state.visible.length ? `${id}-${state.selected}` : undefined}
      aria-disabled={props.disabled} contentEditable={!props.disabled} suppressContentEditableWarning
      data-placeholder="告诉我教材、范围或修改要求… 输入 @ 引用文件，也可直接粘贴文件或截图"
      onInput={state.onInput} onKeyDown={state.onKeyDown} onPaste={state.onPaste}
      onDrop={event => event.preventDefault()}
      onCompositionStart={state.onCompositionStart} onCompositionEnd={state.onCompositionEnd}
      onKeyUp={state.remember} onMouseUp={state.remember} onBlur={state.remember}
      className="min-h-[72px] max-h-40 w-full overflow-y-auto whitespace-pre-wrap break-words bg-transparent text-xs leading-6 text-zinc-900 outline-none empty:before:pointer-events-none empty:before:text-zinc-400 empty:before:content-[attr(data-placeholder)] sm:text-sm aria-disabled:opacity-60" />
    {state.error && <p role="alert" className="mt-1 text-xs text-rose-700">{state.error}</p>}
  </div>;
});
