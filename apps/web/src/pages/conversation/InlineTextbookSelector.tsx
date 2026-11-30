import { useEffect, useRef, useState } from 'react';
import type { TextbookSummary } from '../../types/spec';
import { TextbookCover } from './TextbookCoverDialog';
import { useFullTextbookCatalogue } from './useFullTextbookCatalogue';
import { dimensions, cascadeOptions, changeFilter, filterCatalogue, type CatalogueFilters } from './textbookCascade';
import { TextbookDirectoryDialog } from './TextbookDirectoryDialog';
import { WorkbenchSelect } from '../../components/WorkbenchSelect';

import type { useTextbookBatch } from './useTextbookBatch';

const PAGE_SIZE = 30;
export function InlineTextbookSelector({ chosen, busy, query, onQuery, onChoose, onApplyScope, selectionForMaterial, operationError, batch, onBatchSave }: {
  batch?: ReturnType<typeof useTextbookBatch>; onBatchSave?: () => void;
  onApplyScope?: (material: TextbookSummary, ids: string[], hash: string) => Promise<boolean>;
  selectionForMaterial?: (id: string) => string[]; operationError?: string;
  items: TextbookSummary[]; chosen: TextbookSummary | null; loading: boolean; error: string; busy?: boolean;
  query: string; onQuery: (value: string) => void; onSearch: () => void;
  onChoose: (material: TextbookSummary) => void; onRetry: () => void;
}) {
  const catalogue = useFullTextbookCatalogue();
  const [filters, setFilters] = useState<CatalogueFilters>({});
  const [search, setSearch] = useState('');
  const [expanded, setExpanded] = useState(true);
  const [shown, setShown] = useState(PAGE_SIZE);
  const [preview, setPreview] = useState<TextbookSummary | null>(null);
  const list = useRef<HTMLDivElement>(null);
  const sentinel = useRef<HTMLDivElement>(null);
  useEffect(() => { setExpanded(!chosen); }, [chosen?.id]);
  useEffect(() => { setShown(PAGE_SIZE); if (list.current) list.current.scrollTop = 0; }, [catalogue.items, filters, search]);
  const visible = filterCatalogue(catalogue.items, filters, search);
  const hasMore = shown < visible.length;
  useEffect(() => {
    if (!expanded || !hasMore || catalogue.loading || !list.current || !sentinel.current || typeof IntersectionObserver === 'undefined') return;
    const observer = new IntersectionObserver(entries => {
      if (entries.some(entry => entry.isIntersecting)) setShown(value => Math.min(value + PAGE_SIZE, visible.length));
    }, { root: list.current, rootMargin: '0px 0px 120px 0px' });
    observer.observe(sentinel.current);
    return () => observer.disconnect();
  }, [expanded, hasMore, catalogue.loading, visible.length, shown]);
  return <section aria-label="选择教材" className="mt-4 rounded-xl border border-zinc-200 p-3">
    <div className="flex flex-wrap items-center justify-between gap-2">
      <h4 className="text-sm font-semibold">选择教材</h4>
      {chosen && <button type="button" disabled={busy} onClick={() => setExpanded(old => !old)} className="rounded-lg border px-3 py-1.5">{expanded ? '收起教材列表' : '更换教材'}</button>}
    </div>
    <p className="mt-1 text-xs text-zinc-500">{batch ? '勾选多本同学科教材可一次添加整册。只考部分章节时，点击封面选择范围。' : '按教材分类筛选，点击封面查看目录后选择。'}</p>
    {chosen && <div aria-label="已选教材" className="mt-3 flex items-center gap-3 rounded-lg bg-zinc-50 p-3">
      <div className="w-20 shrink-0"><TextbookCover material={chosen} compact /></div>
      <div className="min-w-0"><p className="font-medium">{chosen.title}</p>
        <button type="button" onClick={() => setPreview(chosen)} className="mt-2 text-sm text-emerald-800 underline">查看已选教材目录</button></div>
    </div>}
    {expanded && <>
      <form className="mt-3 flex gap-2" onSubmit={event => { event.preventDefault(); setSearch(query.trim()); }}>
        <input aria-label="搜索教材" value={query} onChange={event => onQuery(event.target.value)}
          placeholder="输入教材名或关键词" maxLength={60} className="min-w-0 flex-1 rounded-lg border p-2" />
        <button type="submit" disabled={catalogue.loading} className="rounded-lg border px-3 py-1.5">搜索</button>
      </form>
      <div className="mt-3 grid grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-3">
        {dimensions.map(([key,label], index) => <label key={key} className="flex min-w-0 flex-col gap-1 text-xs text-zinc-600">{label}
          <WorkbenchSelect ariaLabel={`教材${label}筛选`} value={filters[key] || ''} disabled={catalogue.loading}
            options={[{ value: '', label: `全部${label}` }, ...cascadeOptions(catalogue.items, filters, index).map(value => ({ value, label: value === '__missing__' ? `未标注${label}` : value }))]}
            onChange={value => setFilters(changeFilter(filters, index, value))} />
        </label>)}
      </div>
      {(search || Object.values(filters).some(Boolean)) && <button type="button" onClick={() => { setSearch(''); onQuery(''); setFilters({}); }} className="mt-3 text-xs text-emerald-800 underline">清除筛选</button>}
      {catalogue.loading && <p role="status" className="mt-3 text-sm text-zinc-500">正在加载教材…</p>}
      {catalogue.error && <div role="alert" className="mt-3 text-red-700">{catalogue.error}<button type="button" onClick={() => void catalogue.lookup('')} className="ml-2 underline">重新读取教材</button></div>}
      {!catalogue.loading && !catalogue.error && <>
        <p role="status" className="mt-3 text-xs text-zinc-600">共 {visible.length} 本，已显示 {Math.min(shown,visible.length)} 本{hasMore ? '，向下滚动加载更多' : ''}</p>
        {!visible.length && <p className="mt-3 text-sm text-zinc-500">没有匹配的教材，请调整筛选条件或关键词。</p>}
        {batch && <div className="mt-2 flex flex-wrap items-center justify-between gap-2">
          <span role="status" className="text-sm">已勾选 {batch.candidates.length} 本</span>
          <button type="button" disabled={busy || batch.reading || !batch.candidates.length} onClick={onBatchSave}
            className="rounded-lg bg-emerald-700 px-3 py-2 text-sm text-white disabled:opacity-50">{batch.reading ? '正在添加…' : '添加勾选教材（整册）'}</button>
        </div>}
        <div ref={list} aria-label="教材封面列表" className="mt-3 grid max-h-[28rem] grid-cols-1 gap-3 overflow-y-auto p-1 sm:grid-cols-2 lg:grid-cols-3">
          {visible.slice(0,shown).map(material => <article key={material.id} className="flex min-w-0 flex-col rounded-xl border border-zinc-200"><button disabled={busy || batch?.reading || Boolean(batch?.candidates.length && batch?.reason(material) && !batch.savedIds.has(material.id))} type="button" onClick={() => setPreview(material)}
            aria-label={`查看${material.title}目录`} className={`rounded-xl border p-3 text-left transition-colors hover:border-emerald-700 focus-visible:outline-2 focus-visible:outline-emerald-700 ${chosen?.id === material.id ? 'border-emerald-700 bg-emerald-50' : 'border-zinc-200'}`}>
            <TextbookCover material={material} />
            <span className="mt-2 block text-xs font-medium">{material.title}</span>
            <span className="mt-1 block text-xs text-zinc-500">{material.dims?.zxxxjjc?.name || '未标注新旧'} · {material.chapter_status === 'OK' ? `${material.chapter_count} 个目录节点` : '目录待获取'}</span>
          </button>
            {batch && <label className="flex items-center gap-2 px-3 py-2 text-xs">
              <input type="checkbox" aria-label={`勾选整册 ${material.title}`} checked={batch.savedIds.has(material.id) || batch.candidates.some(m=>m.id===material.id)}
                disabled={busy || batch.reading || Boolean(batch.reason(material))} onChange={()=>batch.toggle(material)}/>
              {batch.reason(material) || '勾选整册'}
            </label>}
          </article>)}
          {hasMore && <div ref={sentinel} className="col-span-full py-2 text-center"><button type="button" onClick={() => setShown(value => Math.min(value+PAGE_SIZE,visible.length))} className="rounded-lg border px-4 py-2 text-xs">加载更多教材</button></div>}
        </div>
      </>}
    </>}
    {preview && <TextbookDirectoryDialog key={preview.id} material={preview} busy={busy} initialNodeIds={selectionForMaterial?.(preview.id)} onApplyScope={onApplyScope} operationError={operationError} onChoose={onChoose} onClose={() => setPreview(null)} />}
  </section>;
}
