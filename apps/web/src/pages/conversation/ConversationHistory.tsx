import { useEffect, useState } from 'react';
import { Check, ChevronDown, ChevronRight, FileText, Folder, Pencil, Plus, Search, X } from 'lucide-react';
import { api } from '../../lib/api';
import type { GroupedBatchEntry } from '../../types/batchRun';
import type { WorkbenchSessionSummary } from '../../types/conversation';
import type { useConversation } from './useConversation';
import './conversationHistory.css';

export function ConversationHistory({ state, onClose }: { state: ReturnType<typeof useConversation>; onClose: () => void }) {
  const [query, setQuery] = useState('');
  const [editing, setEditing] = useState<WorkbenchSessionSummary | null>(null);
  const [name, setName] = useState('');
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState('');
  const [batches, setBatches] = useState<GroupedBatchEntry[]>([]);
  const [standaloneIds, setStandaloneIds] = useState<Set<string> | null>(null);
  const [openRuns, setOpenRuns] = useState<Record<string, boolean>>({});

  useEffect(() => {
    let alive = true;
    void api.getGroupedHistory().then(res => {
      if (!alive) return;
      setBatches(res.batches || []);
      setStandaloneIds(new Set((res.standalone || []).map(s => s.session_id)));
    }).catch(() => {});
    return () => { alive = false; };
  }, [state.sessions.length, state.snapshot?.session_id]);

  const needle = query.trim().toLocaleLowerCase();
  const matchedBatches = batches.filter(b =>
    !needle || b.title.toLocaleLowerCase().includes(needle)
    || b.items.some(i => i.title.toLocaleLowerCase().includes(needle)));
  const rows = state.sessions.filter(item =>
    (standaloneIds === null || standaloneIds.has(item.session_id))
    && (item.session_id === editing?.session_id || item.title.toLocaleLowerCase().includes(needle)));
  const busy = state.busy || saving;
  const teacher = state.role === 'teacher';
  const hasInput = Boolean(state.text || state.files.length);
  const cancel = () => { setEditing(null); setError(''); };
  const refresh = (id: string) => id === state.snapshot?.session_id ? state.load(id) : state.reloadHistory();
  const save = async () => {
    if (!editing || busy || !teacher || !name.trim()) return;
    setSaving(true); setError('');
    try {
      await api.renameWorkbenchSession(editing.session_id, editing.version, name.trim());
      cancel();
      await refresh(editing.session_id);
    } catch (err) {
      setError(err instanceof Error ? err.message : '保存失败，请重试');
      if ((err as { status?: number }).status === 409) {
        await refresh(editing.session_id);
        setEditing(null);
      }
    } finally { setSaving(false); }
  };

  return <aside className="history-pane" aria-label="试卷列表和历史记录">
    <header className="history-head"><h2>历史试卷</h2>
      <button type="button" className="history-icon" data-dismiss aria-label="关闭历史试卷"><X size={19} /></button>
    </header>
    <div className="history-tools">
      <label className="history-search"><Search size={16} /><input aria-label="搜索历史试卷" placeholder="搜索批次或试卷名称"
        value={query} onChange={e => setQuery(e.target.value)} /></label>
      <button type="button" className="history-new" disabled={!teacher || busy || hasInput}
        title={hasInput ? '请先发送或清空当前输入和附件' : '新建试卷'}
        onClick={async () => { if (await state.create()) onClose(); }}><Plus size={15} />新建试卷</button>
    </div>
    {error && <p className="history-error" role="alert">{error}</p>}
    <ul className="history-list">
      {matchedBatches.map(batch => {
        const hitChild = Boolean(needle && batch.items.some(i => i.title.toLocaleLowerCase().includes(needle)));
        const expanded = hitChild || Boolean(openRuns[batch.run_id]) || batch.items.some(i => i.child_session_id === state.snapshot?.session_id);
        return <li key={batch.run_id} className="history-batch-group">
          <div className="history-row">
            <button type="button" className="history-icon" aria-label={expanded ? '折叠批次' : '展开批次'}
              onClick={() => setOpenRuns(prev => ({ ...prev, [batch.run_id]: !expanded }))}>
              {expanded ? <ChevronDown size={15} /> : <ChevronRight size={15} />}
            </button>
            <button type="button" className="history-open" disabled={busy || hasInput}
              onClick={() => { state.select(batch.source_session_id); onClose(); }}>
              <Folder size={16} aria-hidden="true" />
              <span className="history-label"><strong>{batch.title}</strong>
                <small>{batch.items.length} 套 · {batch.updated_at?.slice(0, 10)}</small></span>
            </button>
          </div>
          {expanded && <ul className="history-batch-children">
            {batch.items.filter(i => !needle || i.title.toLocaleLowerCase().includes(needle) || batch.title.toLocaleLowerCase().includes(needle)).map(child => {
              const current = state.snapshot?.session_id === child.child_session_id;
              return <li key={child.item_id} className="history-row" data-current={current}>
                <button type="button" className="history-open" disabled={busy || (hasInput && !current)}
                  aria-current={current ? 'page' : undefined}
                  onClick={() => { if (!current) state.select(child.child_session_id); onClose(); }}>
                  <FileText size={15} aria-hidden="true" />
                  <span className="history-label"><strong>{child.title}</strong>
                    <small>{current && '当前会话 · '}{child.status}</small></span>
                </button>
              </li>;
            })}
          </ul>}
        </li>;
      })}
      {rows.map(item => {
        const current = state.snapshot?.session_id === item.session_id;
        return <li key={item.session_id} className="history-row" data-current={current}>
          {editing?.session_id === item.session_id ? <form className="history-edit" onSubmit={e => { e.preventDefault(); void save(); }}>
            <input aria-label="会话名称" autoFocus maxLength={100} value={name} disabled={saving}
              onFocus={e => e.target.select()} onChange={e => setName(e.target.value)}
              onKeyDown={e => { if (e.key === 'Escape' && !e.nativeEvent.isComposing) { e.preventDefault(); e.stopPropagation(); if (!saving) cancel(); } }} />
            <button type="submit" className="history-icon" aria-label="保存名称" title="保存名称" disabled={busy || !name.trim()}><Check size={17} /></button>
            <button type="button" className="history-icon" aria-label="取消改名" title="取消" disabled={saving} onClick={cancel}><X size={16} /></button>
          </form> : <>
            <button type="button" className="history-open" disabled={busy || (hasInput && !current)}
              aria-current={current ? 'page' : undefined} title={item.title} onClick={() => { if (!current) state.select(item.session_id); onClose(); }}>
              <FileText size={17} aria-hidden="true" /><span className="history-label"><strong>{item.title}</strong>
                <small>{current && '当前会话 · '}{item.updated_at?.slice(0, 10)}</small></span>
            </button>
            {teacher && <button type="button" className="history-icon" aria-label={'重命名：' + item.title} title="重命名"
              disabled={busy} onClick={() => { setEditing(item); setName(item.title); setError(''); }}><Pencil size={15} /></button>}
          </>}
        </li>;
      })}
    </ul>
    {!rows.length && !matchedBatches.length && <p className="history-empty">{query ? '没有匹配的试卷' : state.error ? '历史列表读取失败' : '暂无历史试卷'}</p>}
    <footer><button type="button" disabled={!teacher || busy || !state.snapshot?.capabilities?.can_message}
      onClick={() => void state.send('查找已保存的历史试卷，并说明可恢复版本')}>查找与恢复历史试卷</button></footer>
  </aside>;
}
