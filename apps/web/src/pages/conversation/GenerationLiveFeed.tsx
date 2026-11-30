import { useEffect, useState } from 'react';
import type { WorkbenchSnapshot } from '../../types/conversation';
import type { Block, QuestionPublic } from '../../types/candidate';
import { MathRenderer } from '../../lib/math';

function PublicBlocks({ blocks, previews }: { blocks: Block[]; previews: Record<string, string> }) {
  return <div className="min-w-0 space-y-2 whitespace-pre-wrap break-words">
    {blocks.map((block, index) => {
      if (block.type !== 'asset') return <MathRenderer key={index} content={[block]} className="min-w-0 overflow-x-auto" />;
      const source = previews[block.asset_id];
      return <figure key={index} className="min-w-0 max-w-full">
        {source && /^data:image\/(?:png|svg\+xml);base64,[A-Za-z0-9+/]+=*$/.test(source)
          ? <img src={source} alt={block.alt} className="h-auto max-w-full" />
          : <p role="alert" className="text-amber-900">公开图示暂不可预览：{block.alt}</p>}
        <figcaption className="text-zinc-500">{block.alt}</figcaption>
      </figure>;
    })}
  </div>;
}

function PublicQuestion({ question, previews }: { question: QuestionPublic; previews: Record<string, string> }) {
  return <div className="min-w-0 space-y-2">
    <PublicBlocks blocks={question.prompt} previews={previews} />
    {question.options.map(option => <div key={option.id} className="flex min-w-0 gap-2">
      <span className="shrink-0 font-medium">{option.label || option.id}.</span>
      <div className="min-w-0 flex-1"><PublicBlocks blocks={option.content} previews={previews} /></div>
    </div>)}
  </div>;
}

export function GenerationLiveFeed({ snapshot, embedded = false }: { snapshot: WorkbenchSnapshot; embedded?: boolean }) {
  const [all, setAll] = useState(false);
  const display = snapshot.generation_display;
  const stream = display?.stream;
  const [now, setNow] = useState(Date.now);
  useEffect(() => {
    if (stream?.status !== 'RUNNING' || !stream.started_at) return;
    setNow(Date.now());
    const timer = window.setInterval(() => setNow(Date.now()), 1000);
    return () => window.clearInterval(timer);
  }, [stream?.slot_id, stream?.repair_attempt, stream?.started_at, stream?.status]);
  if (!display) return null;
  const completed = all ? display.completed : display.completed.slice(-6);
  const start = Date.parse(stream?.started_at || '');
  const end = stream?.status === 'RUNNING' ? now : Date.parse(stream?.updated_at || '');
  const seconds = Number.isFinite(start) && Number.isFinite(end) && end >= start ? Math.floor((end-start)/1000) : null;
  return <section aria-label="实时出题与已完成题目" className={embedded
    ? 'space-y-3 border-t border-zinc-100 pt-3 text-xs leading-6'
    : 'my-3 space-y-3 rounded-xl border border-zinc-200 bg-white p-4 text-xs leading-6'}>
    <div className="flex flex-wrap items-center justify-between gap-2">
      <h3 className="font-semibold text-zinc-900">已完成题面 {display.completed.length} 问</h3>
      {display.completed.length > 6 && <button type="button" onClick={() => setAll(value => !value)}
        className="rounded border border-zinc-300 px-2 py-1">{all ? '仅看最近完成' : '查看全部已完成题目'}</button>}
    </div>
    <div className="space-y-2">
      {completed.map(item => <details key={`${item.slot_id}:${item.number}`} className="rounded-lg bg-zinc-50 px-3 py-2">
        <summary className="cursor-pointer break-words">
          <span className="font-medium">已完成第{item.number}题</span>
          <span className="ml-2 text-zinc-600">：{item.excerpt.slice(0, 90)}{item.excerpt.length > 90 ? '…' : ''}</span>
        </summary>
        {item.question ? <div aria-label={`第${item.number}题完整公开题面`} className="mt-3 min-w-0 space-y-3 text-zinc-700">
          {(item.context || []).map((context, index) => <div key={`${context.local_id}:${index}`} className="min-w-0 rounded border border-zinc-200 p-2">
            <p className="mb-1 text-zinc-500">共用材料</p>
            <PublicQuestion question={context} previews={item.public_asset_previews || {}} />
          </div>)}
          <PublicQuestion question={item.question} previews={item.public_asset_previews || {}} />
        </div> : <p className="mt-2 whitespace-pre-wrap break-words text-zinc-700">{item.excerpt || '题面已保存，完整图片和题目请在成卷后预览。'}</p>}
        <p className="mt-1 text-zinc-500">{item.question ? '完整学生题面；' : '题目片段，完整内容见试卷预览；'}{item.review_required ? '仍需教师复核。' : '检查结果已保存。'}</p>
      </details>)}
    </div>
    {display.failed_numbers.length > 0 && <p className="rounded-lg bg-amber-50 px-3 py-2 text-amber-900">
      第{display.failed_numbers.join('、')}题待修复，未列入已完成题面。
    </p>}
    {stream && <div aria-label="公开题面实时流" className="rounded-lg border border-sky-200 bg-sky-50/60 p-3">
      <p className="font-medium">实时题面 · {stream.status === 'RUNNING' ? '正在生成' : '正在核对'}第{stream.number}题
        {stream.repair_attempt > 0 ? ` · 第${stream.repair_attempt}次修正` : ''}</p>
      {seconds !== null && <p aria-live="off" className="text-zinc-500">本次处理已用时 {Math.floor(seconds/60)} 分 {seconds%60} 秒</p>}
      <p className="text-zinc-500">已接收公开文本 {stream.public_chars} 字 ·
        {stream.updated_at ? ` 最近更新 ${new Date(stream.updated_at).toLocaleTimeString('zh-CN', { hour12: false })}` : ' 等待服务状态'}</p>
      <div className="mt-2 max-h-60 overflow-y-auto whitespace-pre-wrap break-words rounded bg-white p-3 text-zinc-800">
        {stream.preview || '正在等待题面片段，接收到内容后会自动更新。'}
      </div>
      <p className="mt-1 text-zinc-500">公开题面草稿，尚未通过检查；不展示模型私有思考链。</p>
      {stream.events.length > 0 && <ol className="mt-2 text-zinc-600">
        {stream.events.map((event, index) => <li key={`${event.at}:${index}`}>
          {event.at ? new Date(event.at).toLocaleTimeString('zh-CN', { hour12: false }) : ''} · {event.message}
        </li>)}
      </ol>}
    </div>}
  </section>;
}
