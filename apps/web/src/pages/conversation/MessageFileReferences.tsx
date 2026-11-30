import { useState } from 'react';
import type { ConversationMessage, WorkbenchFile, WorkbenchSnapshot } from '../../types/conversation';
import { FileTypeIcon } from './FileTypeIcon';
import { FilePreviewModal } from './FilePreviewModal';
import { messageInlineFiles, registeredInlineFile, type InlineFile } from './messageInlineFiles';

export function MessageFileReferences({ message, snapshot }: { message: ConversationMessage; snapshot: WorkbenchSnapshot }) {
  const [selected, setSelected] = useState<WorkbenchFile | null>(null);
  const { parts, trailing } = messageInlineFiles(message);
  const chip = (file: InlineFile, label: string, key: string | number) => {
    const registered = registeredInlineFile(file, snapshot);
    const available = Boolean(registered?.preview_url || registered?.download_url);
    return <button key={key} type="button" disabled={!available} aria-label={`${label}，${available ? '预览与下载' : '文件不可预览'}`}
      title={available ? `${label}：预览与下载` : `${label}：不属于当前会话或尚未就绪`}
      onClick={() => { if (registered && available) setSelected({ ...registered, name: file.name }); }}
      className="mx-0.5 inline-flex max-w-full items-center gap-1 rounded-md border border-zinc-300 bg-zinc-50 px-1.5 py-0.5 align-middle text-xs text-zinc-800 disabled:cursor-not-allowed disabled:opacity-60">
      <FileTypeIcon name={file.name} mediaType={registered?.media_type || file.media_type} />
      <span className="max-w-[min(240px,60vw)] truncate">{label}</span>
      {file.source_purpose === 'supplementary' && <span className="shrink-0 text-[10px] text-zinc-500">补充资料</span>}
      {!available && <span className="text-[10px]">不可预览</span>}
    </button>;
  };
  return <>
    <div className="whitespace-pre-wrap break-words leading-relaxed text-xs sm:text-sm">
      {parts.map((part, index) => part.file ? chip(part.file, part.text, index) : part.text)}
      {trailing.length > 0 && <span className="ml-1 inline-flex max-w-full flex-wrap gap-1 align-middle">
        {trailing.map(file => chip(file, file.name, file.asset_id))}
      </span>}
    </div>
    {selected && <FilePreviewModal file={selected} onClose={() => setSelected(null)} />}
  </>;
}
