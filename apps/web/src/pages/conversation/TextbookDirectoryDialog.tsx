import { WorkbenchDialog } from './WorkbenchDialog';
import { useEffect, useState } from 'react';
import { X, BookOpen } from 'lucide-react';
import { ChapterCheckboxTree } from './ChapterCheckboxTree';
import { leafIds } from './chapterCheckboxes';
import { api } from '../../lib/api';
import type { TextbookSummary, ChapterTreeNode } from '../../types/spec';

function DirectoryBranch({ nodes, depth = 0 }: { nodes: ChapterTreeNode[]; depth?: number }) {
  return <ul className={depth ? 'ml-4 border-l border-zinc-200 pl-4' : 'space-y-1'}>
    {nodes.map(node => <li key={node.id} className="py-1">
      {node.child_nodes?.length ? <details open={depth === 0}>
        <summary className="cursor-pointer rounded px-2 py-2 font-medium hover:bg-zinc-50 focus-visible:outline-2 focus-visible:outline-emerald-700">{node.title}</summary>
        <DirectoryBranch nodes={node.child_nodes} depth={depth + 1} />
      </details> : <p className="px-2 py-1.5 text-sm text-zinc-700">{node.title}</p>}
    </li>)}
  </ul>;
}

export function TextbookDirectoryDialog({ material, busy, onChoose, onClose, initialNodeIds = [], onApplyScope, operationError }: {
  initialNodeIds?: string[]; operationError?: string;
  onApplyScope?: (material: TextbookSummary, ids: string[], hash: string) => Promise<boolean>;
  material: TextbookSummary; busy?: boolean; onChoose: (item: TextbookSummary) => void; onClose: () => void;
}) {
  const [nodes, setNodes] = useState<ChapterTreeNode[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  const [attempt, setAttempt] = useState(0);
  const [checked, setChecked] = useState<string[]>(initialNodeIds);
  const [hash, setHash] = useState('');
  const [saving, setSaving] = useState(false);
  const [saveError, setSaveError] = useState('');
  useEffect(() => {
    let current = true; setLoading(true); setError(''); setNodes([]);
    if (material.chapter_status && material.chapter_status !== 'OK') {
      setError(material.chapter_status === 'FAILED' ? '这本教材的目录接口暂时拒绝访问，尚未取得目录。' : '平台暂未提供这本教材的章节目录。');
      setLoading(false); return;
    }
    void api.getMaterialChapterTree(material.id).then(result => {
      if (!current) return;
      if (!result?.chapters?.length) setError('目录暂时无法读取，请重新加载。');
      else {
        setNodes(result.chapters); setHash(result.catalogue_hash || '');
        const valid = new Set(leafIds(result.chapters));
        setChecked(initialNodeIds.filter(id=>valid.has(id)));
        if (initialNodeIds.some(id=>!valid.has(id))) setSaveError('目录有更新，部分旧节点已不存在，请重新核对勾选。');
      }
    }).catch(() => { if (current) setError('目录加载失败，请重试。'); }).finally(() => { if (current) setLoading(false); });
    return () => { current = false; };
  }, [material.id, material.chapter_status, attempt]);
  return <WorkbenchDialog close={onClose} title={`教材目录：${material.title}`}
    className="m-auto max-h-[90dvh] w-[min(48rem,calc(100vw-2rem))] rounded-xl border border-zinc-200 bg-white p-0 text-zinc-900 backdrop:bg-black/40">
    <header className="flex items-start justify-between gap-4 border-b p-4">
      <div><h3 className="text-base font-semibold">{material.title}</h3><p className="mt-1 text-xs text-zinc-500">章节目录 · {material.dims?.zxxxjjc?.name || '未标注新旧教材'}</p></div>
      <button autoFocus type="button" data-dismiss aria-label="关闭教材目录" className="rounded-lg p-2 hover:bg-zinc-100"><X size={20} /></button>
    </header>
    <div className="max-h-[62dvh] overflow-y-auto p-4">
      {loading && <p role="status">正在读取目录…</p>}
      {error && <div role="alert" className="rounded-lg bg-amber-50 p-3 text-sm text-amber-900">{error}
        {!material.chapter_status && <button type="button" className="ml-2 underline" onClick={() => setAttempt(a => a+1)}>重新加载</button>}</div>}
      {!loading && !error && (onApplyScope ? <><p className="mb-3 text-sm text-zinc-600">已勾选 {checked.length} 项；勾选单元可全选，取消子项后父级为半选。</p><div className="mb-3 flex gap-3 text-sm"><button type="button" disabled={busy || saving} onClick={()=>setChecked(leafIds(nodes))} className="text-emerald-800 underline">全选本册</button><button type="button" disabled={busy || saving || !checked.length} onClick={()=>setChecked([])} className="text-zinc-600 underline disabled:opacity-40">清空勾选</button></div><ChapterCheckboxTree nodes={nodes} selected={checked} onChange={setChecked} disabled={busy || saving}/></> : <DirectoryBranch nodes={nodes} />)}
      {(saveError || operationError) && <p role="alert" className="mt-3 text-sm text-red-700">{operationError || saveError}</p>}
    </div>
    <footer className="flex items-center justify-between gap-3 border-t p-4">
      <span className="text-xs text-zinc-500">{onApplyScope ? '勾选结果将在保存成功后应用。' : '查看目录不会改变已选教材或考查范围。'}</span>
      <button type="button" disabled={busy || saving || loading || Boolean(error) || material.isVisible === false || Boolean(onApplyScope && (!checked.length || !hash))}
        onClick={async () => {
          if (!onApplyScope) { onChoose(material); onClose(); return; }
          setSaving(true); setSaveError('');
          try { if (await onApplyScope(material, checked, hash)) onClose(); else setSaveError('未能保存，请核对提示后重试。'); }
          catch (cause) { setSaveError(cause instanceof Error ? cause.message : '保存失败'); }
          finally { setSaving(false); }
        }} className="flex shrink-0 items-center gap-2 rounded-lg bg-emerald-700 px-4 py-2 text-sm text-white transition-colors hover:bg-emerald-800 disabled:opacity-50">
        <BookOpen size={16} />{saving ? '正在保存…' : onApplyScope ? '保存教材与勾选范围' : '使用这本教材'}
      </button>
    </footer>
  </WorkbenchDialog>;
}
