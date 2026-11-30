import type { FileMentionOption } from './fileMentionTypes';
import { FileTypeIcon } from './FileTypeIcon';
import type { KeyboardEventHandler } from 'react';

export function FileMentionPopup({ id, items, selected, choose, canUpload, onAdd, onKeyDown }: {
  id: string; items: FileMentionOption[]; selected: number; choose: (option: FileMentionOption) => void;
  canUpload: boolean; onAdd: () => void;
  onKeyDown?: KeyboardEventHandler<HTMLDivElement>;
}) {
  return <div onKeyDown={event => { if (event.key === 'Escape') onKeyDown?.(event); }} className="absolute bottom-full left-0 right-0 z-30 mb-2 overflow-hidden rounded-xl border border-zinc-200 bg-white shadow-xl">
    <div id={id} role="listbox" aria-label="选择引用文件" onKeyDown={onKeyDown} className="max-h-56 overflow-y-auto py-1">
      {(['pending', 'uploaded'] as const).map(group => {
        const entries = items.map((item, index) => ({ item, index })).filter(entry => entry.item.group === group);
        return entries.length ? <div role="group" aria-label={group === 'pending' ? '待发送附件' : '本会话已上传'} key={group}>
          <p className="px-3 py-1 text-[10px] font-semibold text-zinc-500">{group === 'pending' ? '待发送附件' : '本会话已上传'}</p>
          {entries.map(({ item, index }) => <button key={item.key} id={`${id}-${index}`} type="button" role="option" tabIndex={-1}
            aria-selected={selected === index} onPointerDown={event => event.preventDefault()} onClick={() => choose(item)}
            className={`flex w-full items-center gap-2 px-3 py-2 text-left text-xs ${selected === index ? 'bg-blue-50 text-blue-900' : 'text-zinc-700 hover:bg-zinc-50'}`}>
            <FileTypeIcon name={item.name} mediaType={item.mediaType} /><span className="min-w-0 break-all">{item.name}</span>
          </button>)}
        </div> : null;
      })}
      {!items.length && <p className="px-3 py-3 text-xs text-zinc-500">没有匹配文件；可先添加参考卷附件，再输入 @ 引用。</p>}
    </div>
    <button type="button" disabled={!canUpload} onPointerDown={event => event.preventDefault()} onClick={onAdd}
      className="w-full border-t border-zinc-100 px-3 py-2 text-left text-xs text-blue-700 disabled:text-zinc-400">添加参考卷附件</button>
  </div>;
}
