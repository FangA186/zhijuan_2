import { useEffect, useMemo, useState } from 'react';
import { Check, X } from 'lucide-react';
import type { PaperListGroupPayload } from '../../types/paperList';
import type { TextbookSummary } from '../../types/spec';
import { WorkbenchSelect } from '../../components/WorkbenchSelect';
import { TextbookCover } from './TextbookCoverDialog';
import { useFullTextbookCatalogue } from './useFullTextbookCatalogue';
import { dimensionValues } from './textbookCascade';
import { bookMetaText, dimOptions, resolveBatchGroups } from './gradeBatchHelpers';
import { WorkbenchDialog } from './WorkbenchDialog';
import './paperList.css';

const INITIAL_PER_GROUP = 6;

export function GradeBatchInner({ remainingPapers, busy, error, onSubmit, onClose, hideHeading = false }: {
  remainingPapers: number;
  busy: boolean;
  error: string;
  onSubmit: (groups: PaperListGroupPayload[]) => Promise<boolean>;
  onClose: () => void;
  hideHeading?: boolean;
}) {
  const { items, loading, error: loadErr } = useFullTextbookCatalogue();
  const [stage, setStage] = useState('');
  const [subject, setSubject] = useState('');
  const [term, setTerm] = useState('');
  const [edition, setEdition] = useState('');
  const [mode, setMode] = useState<'single' | 'parallel'>('single');
  const [perCount, setPerCount] = useState(2);
  const [pickedGroups, setPickedGroups] = useState<string[]>([]);
  const [pickedBooks, setPickedBooks] = useState<Record<string, TextbookSummary>>({});
  const [expanded, setExpanded] = useState<Record<string, boolean>>({});

  const stages = useMemo(() => dimOptions(items, 'zxxxd'), [items]);
  const subjects = useMemo(() => dimOptions(items.filter(m => !stage || dimensionValues(m, 'zxxxd').includes(stage)), 'zxxxk'), [items, stage]);
  const resolved = useMemo(() => resolveBatchGroups(items, { stage, subject, term, edition }), [items, stage, subject, term, edition]);

  useEffect(() => { if (!stage && stages.length) setStage(stages[0]); }, [stages, stage]);
  useEffect(() => {
    if (!subjects.length) return;
    if (!subject || !subjects.includes(subject)) setSubject(subjects.includes('数学') ? '数学' : subjects[0]);
  }, [subjects, subject]);
  useEffect(() => {
    if (!resolved.hasGrades) { if (term) setTerm(''); return; }
    if (!term || !resolved.terms.includes(term)) setTerm(resolved.terms.includes('上册') ? '上册' : '');
  }, [resolved.hasGrades, resolved.terms.join('|')]);
  useEffect(() => {
    if (edition && !resolved.editions.includes(edition)) setEdition('');
  }, [resolved.editions.join('|'), edition]);
  useEffect(() => { setPickedGroups(resolved.groups); }, [resolved.groups.join('|')]);

  const rows = pickedGroups.map(group => ({
    group,
    matches: resolved.pool.filter(m => dimensionValues(m, resolved.groupDim).includes(group)),
  }));

  const pickedList = Object.values(pickedBooks);
  const countPer = mode === 'parallel' ? Math.max(2, perCount) : 1;
  const totalAdd = pickedList.length * countPer;
  const overQuota = totalAdd > remainingPapers;
  const quickAllBooks = rows.every(r => r.matches.length === 1) ? rows.map(r => r.matches[0]) : [];

  const toggleGroup = (g: string) => setPickedGroups(prev =>
    prev.includes(g) ? prev.filter(x => x !== g) : [...prev, g].sort(resolved.sortKey));

  const toggleBook = (book: TextbookSummary) => setPickedBooks(prev => {
    const next = { ...prev };
    if (next[book.id]) delete next[book.id];
    else next[book.id] = book;
    return next;
  });

  const selectQuickAll = () => setPickedBooks(prev => {
    const next = { ...prev };
    quickAllBooks.forEach(b => { next[b.id] = b; });
    return next;
  });

  const submit = async () => {
    if (!pickedList.length || overQuota) return;
    await onSubmit(pickedList.map(book => ({
      mode, paper_count: countPer, title: book.title, material_id: book.id, whole_book: true,
    })));
  };

  return <>
    {!hideHeading && <header className="draft-dialog-heading">
      <h2>{resolved.hasGrades ? '按年级批量添加' : '按册次批量添加'}</h2>
      <button type="button" data-dismiss aria-label="关闭批量添加"><X size={18} /></button>
    </header>}
    <div className="batch-modal-body">
      <div className={`pl-grade-filters${resolved.hasGrades ? '' : ' is-three'}`}>
        <label>学段<WorkbenchSelect ariaLabel="筛选学段" value={stage}
          options={stages.map(v => ({ value: v, label: v }))}
          onChange={v => { setStage(v); setTerm(''); setEdition(''); setExpanded({}); }} /></label>
        <label>学科<WorkbenchSelect ariaLabel="筛选学科" value={subject}
          options={subjects.map(v => ({ value: v, label: v }))}
          onChange={v => { setSubject(v); setEdition(''); setExpanded({}); }} /></label>
        {resolved.hasGrades && <label>册次<WorkbenchSelect ariaLabel="筛选册次" value={resolved.activeTerm}
          options={[{ value: '', label: '全部册次' }, ...resolved.terms.map(v => ({ value: v, label: v }))]}
          onChange={v => setTerm(v)} /></label>}
        <label>版本（可选）<WorkbenchSelect ariaLabel="筛选版本" value={resolved.activeEdition}
          options={[{ value: '', label: '全部版本' }, ...resolved.editions.map(v => ({ value: v, label: v }))]}
          onChange={v => setEdition(v)} /></label>
      </div>
      <div className="pl-mode-left">
        <span className="pl-mode-label">每册出卷：</span>
        <div className="pl-seg">
          <button type="button" className={`pl-seg-btn${mode === 'single' ? ' is-active' : ''}`} onClick={() => setMode('single')}>每册出 1 张</button>
          <button type="button" className={`pl-seg-btn${mode === 'parallel' ? ' is-active' : ''}`} onClick={() => setMode('parallel')}>每册出多张</button>
        </div>
        {mode === 'parallel' && <input type="number" min={2} max={remainingPapers || 12} value={perCount}
          onChange={e => setPerCount(Math.max(2, Number(e.target.value) || 2))} className="pl-inline-num" aria-label="每册试卷张数" />}
        {quickAllBooks.length > 0 && <button type="button" className="pl-cover-more" style={{ marginLeft: 'auto' }}
          onClick={selectQuickAll}>全选当前 {quickAllBooks.length} 册</button>}
      </div>
      {loading ? <p className="batch-muted">正在加载教材目录…</p> : loadErr ? <p className="draft-error">{loadErr}</p> : <>
        {resolved.groups.length > 0 ? <div className="pl-grade-chips" aria-label={resolved.hasGrades ? '可选年级' : '可选册次'}>
          {resolved.groups.map(g => <label key={g} className={`pl-chip-toggle${pickedGroups.includes(g) ? ' is-checked' : ''}`}>
            <input type="checkbox" checked={pickedGroups.includes(g)} onChange={() => toggleGroup(g)} /><span>{g}</span>
          </label>)}
        </div> : <p className="batch-muted">当前筛选条件下暂无可用教材，请调整学段、学科或版本。</p>}
        <div className="pl-grade-sections">
          {rows.map(r => {
            const showAll = Boolean(expanded[r.group]) || r.matches.length <= INITIAL_PER_GROUP;
            const pickedInRow = r.matches.filter(m => Boolean(pickedBooks[m.id]));
            const visibleBooks = showAll ? r.matches : [
              ...pickedInRow.filter(m => !r.matches.slice(0, INITIAL_PER_GROUP).some(x => x.id === m.id)),
              ...r.matches.slice(0, INITIAL_PER_GROUP),
            ];
            return <section key={r.group} className="pl-grade-section" aria-label={r.group}>
              <div className="pl-grade-sec-head">
                <strong>{r.group}</strong>
                {pickedInRow.length > 0 ? <span className="pl-tag">已选 {pickedInRow.length} 本</span>
                  : <span className="batch-muted">点击封面多选，可切换学段继续选（{r.matches.length} 本可选）</span>}
                <span className="pl-grade-sec-count">{pickedInRow.length ? `${pickedInRow.length * countPer} 张` : '未选'}</span>
              </div>
              <div className="pl-cover-grid">
                {visibleBooks.map(m => {
                  const selected = Boolean(pickedBooks[m.id]);
                  return <button key={m.id} type="button" aria-pressed={selected}
                    className={`pl-cover-card${selected ? ' is-selected' : ''}`}
                    onClick={() => toggleBook(m)}>
                    {selected && <span className="pl-cover-check" aria-hidden="true"><Check size={12} /></span>}
                    <TextbookCover material={m} />
                    <span className="pl-cover-title">{m.title}</span>
                    <span className="pl-cover-meta">{bookMetaText(m)}</span>
                  </button>;
                })}
              </div>
              {!showAll && <button type="button" className="pl-cover-more"
                onClick={() => setExpanded(prev => ({ ...prev, [r.group]: true }))}>
                展开全部 {r.matches.length} 本教材
              </button>}
            </section>;
          })}
        </div>
      </>}
      {pickedList.length > 0 && <div className="pl-picked-tray" aria-label="已选跨学段教材">
        <span className="pl-picked-label">已选（{pickedList.length}）</span>
        <div className="pl-picked-pills">
          {pickedList.map(b => <span key={b.id} className="pl-picked-pill" title={b.title}>
            <span className="pl-picked-pill-name">{b.title}</span>
            <button type="button" className="pl-picked-remove" aria-label={`取消选择 ${b.title}`} onClick={() => toggleBook(b)}><X size={12} /></button>
          </span>)}
        </div>
        <button type="button" className="pl-picked-clear" onClick={() => setPickedBooks({})}>清空</button>
      </div>}
    </div>
    {overQuota && <p role="alert" className="draft-error pl-modal-alert">本次共 {totalAdd} 张，超出当前剩余额度（还可加入 {remainingPapers} 张）</p>}
    {error && <p role="alert" className="draft-error pl-modal-alert">{error}</p>}
    <footer className="batch-modal-foot">
      <span className="batch-muted" style={{ marginRight: 'auto' }}>已选 {pickedList.length} 本 · 共 {totalAdd} 张（支持跨学段／跨学科混选）</span>
      <button type="button" onClick={onClose}>取消</button>
      <button type="button" className="six-primary" disabled={busy || !pickedList.length || overQuota}
        onClick={() => void submit()}>确认添加（{totalAdd} 张）</button>
    </footer>
  </>;
}

export function GradeBatchAddModal({ open, remainingPapers, busy, error, onSubmit, onClose }: {
  open: boolean;
  remainingPapers: number;
  busy: boolean;
  error: string;
  onSubmit: (groups: PaperListGroupPayload[]) => Promise<boolean>;
  onClose: () => void;
}) {
  if (!open) return null;
  return <WorkbenchDialog title="按年级批量添加" close={onClose} className="draft-tool-dialog pl-grade-dialog">
    <GradeBatchInner remainingPapers={remainingPapers} busy={busy} error={error} onSubmit={onSubmit} onClose={onClose} />
  </WorkbenchDialog>;
}
