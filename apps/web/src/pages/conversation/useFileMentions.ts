import { saveMentionPositions, restoreMentionPositions } from './mentionResume';
import { useEffect, useRef, useState } from 'react';
import type { KeyboardEvent, ClipboardEvent } from 'react';
import type { FileMentionOption } from './fileMentionTypes';
import { atQuery, caretPrefixCharacter, createMentionChip, insertPlainText, placeCaret, pruneMentionChips,
  readMentionDraft, removeAdjacentChip, selectionInside, MENTION_ATTRIBUTE } from './fileMentionDOM';
import { filterMentions } from './fileMentionOptions';
import { clipboardAttachments, pastedAttachmentError } from './clipboardAttachments';

export function useFileMentions({ sessionId, text, onChange, options, files, disabled, canUpload, onFiles }: {
  sessionId?:string; text: string; onChange: (text: string) => void; options: FileMentionOption[]; files: File[]; disabled: boolean;
  canUpload?: boolean; onFiles?: (files: File[]) => void;
}) {
  const root = useRef<HTMLDivElement>(null);
  const latest = useRef({ text, onChange, options, files, disabled }); latest.current = { text, onChange, options, files, disabled };
  const composing = useRef(false), savedCaret = useRef<Range | null>(null), lastText = useRef<string | undefined>(undefined);
  const lastEmitted = useRef<string | undefined>(undefined);
  const [trigger, setTrigger] = useState<{ query: string; range: Range } | null>(null);
  const [selected, setSelected] = useState(0), [error, setError] = useState('');
  const draft = () => root.current ? readMentionDraft(root.current, latest.current.options, latest.current.files)
    : { text: latest.current.text, refs: {} };
  const remember = () => { if (root.current) savedCaret.current = selectionInside(root.current); };
  const changed = () => {
    const value = draft(); lastEmitted.current = value.text; latest.current.onChange(value.text);
    setError(value.text.length > 8000 ? '内容不能超过8000字，请删减后再发送。' : '');
    remember();
  };
  const refreshQuery = () => {
    if (root.current && !latest.current.disabled && !composing.current) {
      setTrigger(atQuery(root.current)); setSelected(0);
    }
  };
  useEffect(() => {
    if (!root.current || composing.current || lastText.current === text) return;
    lastText.current = text;
    if (lastEmitted.current === text) { lastEmitted.current = undefined; return; }
    if (draft().text !== text) {
      root.current.replaceChildren(document.createTextNode(text));
      if (sessionId) restoreMentionPositions(root.current,sessionId,text,options,files,changed,()=>!latest.current.disabled);
    }
  }, [text]);
  useEffect(() => {
    if (!root.current) return;
    if (pruneMentionChips(root.current, options)) changed();
    for (const button of root.current.querySelectorAll<HTMLButtonElement>(`[${MENTION_ATTRIBUTE}] button`)) button.disabled = disabled;
    if (disabled) setTrigger(null);
  }, [options, files, disabled]);
  useEffect(()=>{
    if (!sessionId || typeof window==='undefined') return;
    const id=sessionId;
    const save=()=>{if (root.current && id) saveMentionPositions(root.current,id,latest.current.options,latest.current.files)};
    window.addEventListener('pagehide',save);
    return ()=>window.removeEventListener('pagehide',save);
  },[sessionId]);
  const visible = filterMentions(options, trigger?.query || '');
  const activeIndex = Math.min(selected, Math.max(0, visible.length - 1));
  const choose = (option: FileMentionOption) => {
    if (!root.current || !trigger || latest.current.disabled || composing.current) return;
    const available = latest.current.options.find(item => item.key === option.key);
    if (!available) { setTrigger(null); return; }
    option = available;
    const current = draft();
    const unique = new Set(Array.from(root.current.querySelectorAll(`[${MENTION_ATTRIBUTE}]`))
      .map(chip => chip.getAttribute(MENTION_ATTRIBUTE)));
    if (!unique.has(option.key) && unique.size >= 10) { setError('一次最多引用10个文件。'); return; }
    if (current.text.length + option.name.length + 2 - (trigger.query.length + 1) > 8000) {
      setError('内容不能超过8000字，请删减后再引用。'); return;
    }
    const range = trigger.range;
    if (!root.current.contains(range.startContainer)) { setTrigger(null); return; }
    range.deleteContents();
    const chip = createMentionChip(option, changed, () => !latest.current.disabled && !composing.current);
    const space = document.createTextNode(' ');
    range.insertNode(space); range.insertNode(chip); range.setStart(space, 1); range.collapse(true);
    root.current.focus(); placeCaret(range); setTrigger(null); setError(''); changed();
  };
  const openMenu = () => {
    if (!root.current || latest.current.disabled || composing.current) return;
    const prior = selectionInside(root.current) || savedCaret.current;
    root.current.focus();
    const caret = prior && root.current.contains(prior.startContainer) ? prior : null;
    if (caret) placeCaret(caret);
    const query = atQuery(root.current);
    if (query) { setTrigger(query); setSelected(0); return; }
    const token = /[A-Za-z0-9._%+@-]/.test(caretPrefixCharacter(root.current)) ? ' @' : '@';
    insertPlainText(root.current, token, caret);
    changed(); refreshQuery();
  };
  const onKeyDown = (event: KeyboardEvent<HTMLDivElement>) => {
    if (composing.current || event.nativeEvent.isComposing || event.keyCode === 229 || disabled) return;
    if (trigger && ['ArrowDown', 'ArrowUp', 'Enter', 'Escape'].includes(event.key)) {
      event.preventDefault(); event.stopPropagation();
      if (event.key === 'Escape') { setTrigger(null); root.current?.focus(); }
      else if (event.key === 'Enter') { if (visible[activeIndex]) choose(visible[activeIndex]); }
      else if (visible.length) setSelected(index => (Math.min(index, visible.length - 1) + (event.key === 'ArrowDown' ? 1 : -1) + visible.length) % visible.length);
      return;
    }
    if (root.current && ['Backspace', 'Delete'].includes(event.key) && removeAdjacentChip(root.current, event.key === 'Backspace')) {
      event.preventDefault(); changed(); refreshQuery();
    }
  };
  const onPaste = (event: ClipboardEvent<HTMLDivElement>) => {
    event.preventDefault(); if (!root.current || disabled || composing.current) return;
    const clipboard = clipboardAttachments(event.clipboardData);
    if (clipboard.nativeFile) {
      setTrigger(null);
      if (!canUpload || !onFiles) { setError('当前状态不允许添加附件，请等待请求结束或切换教师角色。'); return; }
      if (!clipboard.files.length) {
        setError('无法读取剪贴板中的文件，请先在微信下载完成后重新复制，或使用“添加参考卷”选择文件。'); return;
      }
      const message = pastedAttachmentError(files, clipboard.files);
      setError(message); if (!message) onFiles(clipboard.files);
      return;
    }
    const value = event.clipboardData.getData('text/plain');
    if (draft().text.length + value.length > 8000) { setError('粘贴后内容超过8000字，未插入。'); return; }
    insertPlainText(root.current, value); changed(); refreshQuery();
  };
  return { root, trigger, visible, selected: activeIndex, error, choose, openMenu, draft, onKeyDown, onPaste, remember,
    isComposing: () => composing.current,
    onInput: () => { if (!composing.current) { changed(); refreshQuery(); } },
    onCompositionStart: () => { composing.current = true; setTrigger(null); },
    onCompositionEnd: () => { composing.current = false; changed(); refreshQuery(); } };
}
