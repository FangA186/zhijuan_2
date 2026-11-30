import { useEffect, useRef } from 'react';
import type { WorkbenchSnapshot } from '../../types/conversation';
import { readableTextFromStream } from './readableStream';

/** Debug panel: raw streaming output and non-body events (temporary, flag-gated server side). */
export function WorkbenchRailDebug({ snapshot }: { snapshot: WorkbenchSnapshot | null }) {
  const textRef = useRef<HTMLPreElement | null>(null);
  const events = (snapshot?.debug_events || []).filter(item =>
    (item.raw as { event?: string } | undefined)?.event !== 'message.delta');
  useEffect(() => {
    const node = textRef.current;
    if (node) node.scrollTop = node.scrollHeight;
  }, [snapshot?.debug_text]);
  return <div className="p-3 text-xs">
    <div className="mb-2 rounded border border-zinc-200 p-2">
      <p className="font-medium">流式拼接输出（已收 {snapshot?.debug_text_chars ?? (snapshot?.debug_text || '').length} 字，实时追加）</p>
      <pre ref={textRef} className="mt-1 h-72 overflow-auto whitespace-pre-wrap break-all text-[11px] leading-4 text-zinc-600">{snapshot?.debug_text || '等待模型返回首个增量…'}</pre>
      {readableTextFromStream(snapshot?.debug_text).length > 0 && <details className="mt-2" open>
        <summary className="cursor-pointer text-[11px] font-medium text-zinc-700">可读文字（从 JSON 输出中提取）</summary>
        <ol className="mt-1 max-h-60 overflow-auto list-decimal pl-5 text-[11px] leading-5 text-zinc-700">
          {readableTextFromStream(snapshot?.debug_text).map((line, index) => <li key={index}>{line}</li>)}
        </ol>
      </details>}
      <p className="mt-1 text-[11px] text-zinc-500">下面只列非正文事件（reasoning / tool / run）；正文 delta 已合并到上面。</p>
    </div>
    {!events.length && <p className="text-zinc-500 leading-5">本次任务没有原始事件：开关未开，或任务在开启前就已结束。开启后只记录新发起的任务。</p>}
    {events.map((item, index) => <details key={index} className="mb-1.5 rounded border border-zinc-200 p-2">
      <summary className="cursor-pointer font-medium">{String((item.raw as { event?: string } | undefined)?.event ?? item.event)}</summary>
      <pre className="mt-1 max-h-72 overflow-auto whitespace-pre-wrap break-all text-[11px] leading-4 text-zinc-600">{JSON.stringify(item.raw ?? item, null, 2)}</pre>
    </details>)}
  </div>;
}
