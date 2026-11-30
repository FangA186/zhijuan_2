import { useEffect, useRef, useState } from 'react';
import type { WorkbenchSnapshot } from '../../types/conversation';

const BASE = import.meta.env.VITE_API_BASE_URL || 'http://localhost:8000/v1';
const COLLAPSE_KEY = 'zhijuan_live_paper_collapsed';

/** A real DOCX rendered in the page while questions are still being generated. */
export function ConversationLivePaper({ snapshot }: { snapshot: WorkbenchSnapshot | null }) {
  const host = useRef<HTMLDivElement>(null);
  const etag = useRef<string | null>(null);
  const sessionId = snapshot?.session_id;
  const workflow = snapshot?.workflow;
  const task = snapshot?.task;
  const active = ['planning', 'generating', 'reconciling'].includes(workflow?.stage || '')
    || task?.status === 'RUNNING' || task?.status === 'QUEUED';
  const canPreview = Boolean(workflow?.generation_job_id) || active;
  const [state, setState] = useState<'loading' | 'ready' | 'empty'>('loading');
  const [reload, setReload] = useState(0);
  const [collapsed, setCollapsed] = useState(() => sessionStorage.getItem(COLLAPSE_KEY) === '1');

  useEffect(() => {
    if (active) setCollapsed(false);
  }, [active]);

  const toggle = () => {
    setCollapsed(value => {
      sessionStorage.setItem(COLLAPSE_KEY, value ? '0' : '1');
      return !value;
    });
  };

  useEffect(() => {
    if (!sessionId || !canPreview || collapsed) return;
    let cancelled = false;
    const load = async () => {
      try {
        const response = await fetch(`${BASE}/workbench/sessions/${sessionId}/live-document`, {
          cache: 'no-store', headers: etag.current ? { 'If-None-Match': etag.current } : {},
        });
        if (response.status === 304) return;
        if (!response.ok) throw new Error('preview pending');
        const nextEtag = response.headers.get('ETag');
        const buffer = await response.arrayBuffer();
        if (cancelled || !host.current) return;
        etag.current = nextEtag;
        host.current.innerHTML = '';
        const { renderAsync } = await import('docx-preview');
        await renderAsync(buffer, host.current, undefined, { className: 'docx', inWrapper: true });
        if (!cancelled) setState('ready');
      } catch {
        if (!cancelled && !host.current?.childElementCount) setState('empty');
      }
    };
    void load();
    const timer = window.setInterval(load, 5000);
    return () => { cancelled = true; window.clearInterval(timer); };
  }, [sessionId, canPreview, collapsed, workflow?.stage, task?.completed_questions, reload]);

  if (!canPreview) return null;
  const progress = task?.completed_questions != null && task?.total_questions != null
    ? `题目进度 ${task.completed_questions} / ${task.total_questions}` : '每 5 秒刷新';
  return (
    <section aria-label="实时 Word 预览" className="mx-auto mb-2 w-full shrink-0 overflow-hidden rounded-xl border border-zinc-200 bg-zinc-50 lg:w-[80vw]">
      <header className="flex flex-wrap items-center justify-between gap-2 border-b border-zinc-200 px-3 py-2 text-xs font-medium text-zinc-700">
        <div className="flex flex-wrap items-center gap-2">
          <span>{active ? '实时 Word 预览（生成中）' : 'Word 预览（当前生成结果）'}</span>
          <span className="text-zinc-400">不是最终版式</span>
        </div>
        <div className="flex items-center gap-3 whitespace-nowrap text-zinc-500">
          <span>{progress}</span>
          <button type="button" onClick={toggle} className="whitespace-nowrap rounded border border-zinc-300 px-2 py-0.5 hover:bg-zinc-100">
            {collapsed ? '展开' : '收起'}
          </button>
        </div>
      </header>
      {collapsed && <p className="px-3 py-2 text-xs text-zinc-500">点击“展开”查看已生成题目的 Word 预览；生成中会随题目自动更新。</p>}
      <div className="h-[80dvh] min-h-[320px] overflow-auto bg-zinc-200/70 p-3" style={{ display: collapsed ? 'none' : undefined }}>
        <div ref={host} className="live-paper mx-auto w-fit bg-white shadow" />
        {state === 'loading' && <p className="p-4 text-center text-xs text-zinc-500">正在加载 Word 预览…</p>}
        {state === 'empty' && <p className="p-4 text-center text-xs text-zinc-500">
          题目生成后会按顺序出现在这里；也可以用
          <a className="mx-1 text-blue-600 underline" href={`${BASE}/workbench/sessions/${sessionId}/live-document`}>
            下载当前预览 DOCX
          </a>
          查看。
          <button type="button" onClick={() => { setState('loading'); setReload(value => value + 1); }}
            className="ml-2 rounded border border-zinc-300 px-2 py-0.5 hover:bg-zinc-100">重试</button>
        </p>}
      </div>
    </section>
  );
}
