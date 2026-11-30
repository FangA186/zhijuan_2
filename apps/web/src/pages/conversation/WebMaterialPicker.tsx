import { WorkbenchDialog } from './WorkbenchDialog';
import { WorkbenchSelect } from '../../components/WorkbenchSelect';
import { useEffect, useRef, useState } from 'react';
import { Globe, X } from 'lucide-react';
import type { useConversation } from './useConversation';

type State = ReturnType<typeof useConversation>;
type Source = {title: string; url: string; date: string; text: string; truncated: boolean};
type Result = {request_id: string; items: Source[]};

export function WebMaterialPicker({state, compact=false}: {state: State; compact?: boolean}) {
  const [open, setOpen] = useState(false);
  const enabled = state.role === 'teacher' && !state.busy && state.snapshot?.capabilities.can_upload;
  return <>
    <button type="button" className={compact ? 'wb-icon-button' : 'requirements-source'} aria-label="查找公开资料" title="查找公开资料" disabled={!enabled} onClick={() => setOpen(true)}>
      <Globe size={compact ? 18 : 26}/>{!compact && <span>查找公开资料<small>搜索考纲或地方素材</small></span>}
    </button>
    {open && enabled && <WebMaterialDialog state={state} close={() => setOpen(false)}/>}
  </>;
}

function WebMaterialDialog({state, close}: {state: State; close: () => void}) {
  const active = useRef<AbortController | null>(null);
  const ticket = useRef<{signature: string; id: string} | undefined>(undefined);
  const [mode, setMode] = useState<'search'|'fetch'>('search');
  const [value, setValue] = useState('');
  const [result, setResult] = useState<Result>();
  const [selected, select] = useState(0);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');
  const endpoint = '/v1/workbench/sessions/' + encodeURIComponent(state.snapshot!.session_id) + '/web-materials';
  const item = result?.items[selected];
  useEffect(() => {
    return () => { active.current?.abort(); };
  }, []);
  function reset() {
    setResult(undefined); setError(''); select(0);
  }
  async function run(add: boolean) {
    if (active.current) return;
    const controller = new AbortController();
    active.current = controller;
    setBusy(true); setError('');
    try {
      if (add && result && item) {
        const response = await fetch(endpoint + '/' + result.request_id + '/sources/' + selected,
          {signal: controller.signal});
        if (!response.ok) throw Error('资料读取失败，请重试');
        const blob = await response.blob();
        if (controller.signal.aborted) return;
        const title = item.title.replace(/[\\/:*?"<>|\x00-\x1f]/g, ' ').slice(0,80);
        const file = new File([blob], '公开资料-' + title + '.docx', {type: blob.type});
        state.markWebSupplement(file);
        state.setFiles(previous => [...previous, file]);
        close();
      } else {
        reset();
        const signature = JSON.stringify([mode, value.trim()]);
        if (ticket.current?.signature !== signature) ticket.current = {signature, id: crypto.randomUUID()};
        const response = await fetch(endpoint, {method: 'POST', signal: controller.signal,
          headers: {'Content-Type':'application/json'},
          body: JSON.stringify({operation:mode,value:value.trim(),request_id:ticket.current.id})});
        if (!response.ok) {
          const detail = (await response.json()).detail;
          if (response.status >= 400 && response.status < 500 && response.status !== 409) ticket.current = undefined;
          throw Error(typeof detail === 'string' ? detail : '请求未完成，请检查关键词或网址');
        }
        const data: Result = await response.json();
        if (!controller.signal.aborted) { setResult(data); ticket.current = undefined; }
      }
    } catch (cause) {
      if (!controller.signal.aborted) setError(cause instanceof Error ? cause.message : '资料读取失败');
    } finally {
      active.current = null;
      if (!controller.signal.aborted) setBusy(false);
    }
  }
  return <WorkbenchDialog className="library-dialog" title="查找公开资料" close={close}>
    <header className="draft-dialog-heading"><h2>查找公开资料</h2>
      <button data-dismiss aria-label="关闭公开资料"><X size={20}/></button>
    </header>
    <fieldset disabled={busy}>
      <div className="mb-3 flex gap-4">
        {(['search','fetch'] as const).map(key => <label key={key}>
          <input type="radio" checked={mode === key} onChange={() => {setMode(key); setValue(''); reset();}}/>
          {key === 'search' ? ' 关键词搜索' : ' 读取网址'}</label>)}
      </div>
      <form onSubmit={e => {e.preventDefault(); void run(false);}}>
        <input autoFocus value={value} aria-label={mode === 'search' ? '搜索词' : '网页地址'}
          placeholder={mode === 'search' ? '例如：云南 职教高考 语文 考试说明' : '输入公开网页的完整网址'}
          maxLength={mode === 'search' ? 128 : 8192} onChange={e => {setValue(e.target.value); reset();}}/>
        <div className="my-3 flex flex-wrap items-center justify-between gap-2 text-sm">
          <span>DeepSeek 成功返回结果每次 ¥0.005</span>
          <button className="draft-primary" disabled={!value.trim()}>{busy ? '处理中…' : mode === 'search' ? '搜索网页' : '读取正文'}</button>
        </div>
      </form>
      {result && !result.items.length && <p>没有找到可用资料。</p>}
      {result && result.items.length > 0 && <>
        <WorkbenchSelect ariaLabel="选择网页资料" value={String(selected)} disabled={busy}
          options={result.items.map((s, i) => ({ value: String(i), label: s.title }))}
          onChange={v => select(Number(v))} />
        {item && <><p className="text-sm"><a href={item.url} target="_blank" rel="noreferrer" className="text-emerald-800 underline">打开原网页</a>
          {' · '}{new URL(item.url).hostname} {item.date}</p>
          <div className="max-h-[35dvh] overflow-auto whitespace-pre-wrap break-words text-sm">{item.text || '未取得正文或摘要'}</div>
          {item.truncated && <p>显示并引用前 12,000 个字符。</p>}
          <footer><button className="draft-primary" disabled={!item.text || state.files.length >= 10}
            onClick={() => void run(true)}>加入待发补充资料</button></footer>
        </>}
      </>}
    </fieldset>
    {error && <p role="alert" className="text-red-700">{error}</p>}
  </WorkbenchDialog>;
}
