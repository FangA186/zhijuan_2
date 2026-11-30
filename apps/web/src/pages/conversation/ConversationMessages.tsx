// @refresh reset
import { Fragment, useEffect, useRef } from 'react';
import type { WorkbenchSnapshot } from '../../types/conversation';
import { MessageExecution } from './MessageExecution';
import { ConversationAgentSteps } from './ConversationAgentSteps';
import { MessageFileReferences } from './MessageFileReferences';
import { WorkbenchStatusCard } from './WorkbenchStatusCard';
import { buildMessageSteps } from './messageSteps';

export function ConversationMessages({ snapshot, busy, state, onOpenPanel, onExport, onOpenSession }: {
  snapshot: WorkbenchSnapshot | null; busy?: boolean; state: any; onOpenPanel: (panel: any) => void;
  onExport: (type: 'student_pdf' | 'teacher_pdf' | 'json') => void; onOpenSession: (id: string) => void;
}) {
  const containerRef = useRef<HTMLDivElement>(null);
  const endRef = useRef<HTMLDivElement>(null);
  const isAtBottomRef = useRef(true);
  const prevSessionId = useRef(snapshot?.session_id);

  const handleScroll = () => {
    const el = containerRef.current;
    if (!el) return;
    isAtBottomRef.current = el.scrollHeight - el.scrollTop - el.clientHeight < 120;
  };

  useEffect(() => {
    const isNew = prevSessionId.current !== snapshot?.session_id;
    prevSessionId.current = snapshot?.session_id;
    const lastRole = snapshot?.messages?.slice(-1)[0]?.role;
    if (isNew || lastRole === 'user' || isAtBottomRef.current) {
      endRef.current?.scrollIntoView({ behavior: isNew ? 'auto' : 'smooth', block: 'end' });
    }
  }, [snapshot?.session_id, snapshot?.messages.length, snapshot?.generation_display?.completed.length, snapshot?.generation_display?.stream?.public_chars]);

  const lastAssistantId = snapshot?.messages.filter(m => m.role === 'assistant').slice(-1)[0]?.id;

  return (
    <div ref={containerRef} onScroll={handleScroll} role="log" aria-label="工作台对话记录" aria-live="polite" className="min-h-0 flex-1 space-y-5 overflow-y-auto p-4 pb-28 sm:p-6 sm:pb-32 bg-zinc-50/40">
      {!snapshot?.messages.length && (
        <div className="anim-fade-in-up mx-auto max-w-lg py-12 text-center">
          <div className="mx-auto flex h-12 w-12 items-center justify-center rounded-2xl bg-zinc-900 text-lg font-bold text-white shadow-xs">卷</div>
          <h1 className="mt-4 text-base font-semibold text-zinc-900">从一份参考卷，开始新的命题</h1>
          <p className="mt-2 text-xs leading-6 text-zinc-500">上传原卷 Word/PDF，或告知教材、单元考查范围。结构提取、蓝图规划与全真排版导出均在当前会话完成。</p>
        </div>
      )}

      {snapshot?.messages.map(message => {
        const isAssistant = message.role === 'assistant';
        const isUser = message.role === 'user';
        const steps = isAssistant ? buildMessageSteps(snapshot, message.id, lastAssistantId) : [];

        return (
          <Fragment key={message.id}><article aria-label={isUser ? '用户消息' : isAssistant ? '助手消息' : '系统消息'} className={`anim-fade-in-up flex ${isUser ? 'justify-end' : 'justify-start'}`}>
            <div className={`max-w-[92%] sm:max-w-[85%] rounded-2xl px-4 py-3.5 text-xs sm:text-sm shadow-xs ${isUser ? 'bg-zinc-900 text-white' : 'border border-zinc-200 bg-white text-zinc-900'}`}>
              {steps.length > 0 && <ConversationAgentSteps steps={steps} />}
              <MessageFileReferences message={message} snapshot={snapshot} />
              {!isUser && <MessageExecution execution={message.execution} onExport={onExport} onOpenSession={onOpenSession} />}
            </div>
          </article>
          {isUser && message.execution && message.execution.status !== 'PENDING' && <div className="flex justify-start">
            <MessageExecution execution={message.execution} onExport={onExport} onOpenSession={onOpenSession} />
          </div>}
          </Fragment>
        );
      })}
      {snapshot && <div className="pt-1"><WorkbenchStatusCard snapshot={snapshot} busy={busy} state={state} onOpenPanel={onOpenPanel} /></div>}
      <div ref={endRef} />
    </div>
  );
}
