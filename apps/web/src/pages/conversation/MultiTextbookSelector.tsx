import { useState } from 'react';
import type { TextbookSummary } from '../../types/spec';
import type { CurriculumSelection, SelectedTextbook, TextbookScopeRequest } from '../../types/curriculumSelection';
import { SelectedScopeTree } from './SelectedScopeTree';
import { InlineTextbookSelector } from './InlineTextbookSelector';
import { TextbookDirectoryDialog } from './TextbookDirectoryDialog';

import { ExamPresetPicker } from './ExamPresetPicker';
import { selectedExamPreset } from './examTextbookPresets';
import { useTextbookBatch } from './useTextbookBatch';

const asMaterial=(book:SelectedTextbook):TextbookSummary=>({id:book.material_id,title:book.title,dims:book.dims,isVisible:true});
export function MultiTextbookSelector({selection,busy,error,onSave,legacyMaterial}:{
  selection?:CurriculumSelection|null;busy:boolean;error?:string;
  legacyMaterial?:TextbookSummary|null;onSave:(items:TextbookScopeRequest[])=>Promise<boolean>;
}) {
  const books=selection?.textbooks || [];
  const batch=useTextbookBatch(books,onSave);
  const [adding,setAdding]=useState(!books.length);const [query,setQuery]=useState('');
  const [editing,setEditing]=useState<TextbookSummary|null>(null);
  const requests=():TextbookScopeRequest[]=>books.map(book=>({material_id:book.material_id,node_ids:book.node_ids,catalogue_hash:book.catalogue_hash}));
  const apply=async(material:TextbookSummary,ids:string[],hash:string)=>{
    if(books.length && books[0].dims?.zxxxk?.name!==material.dims?.zxxxk?.name) throw Error('目前支持同学科多教材；请选相同学科的教材。');
    const next=requests();const row={material_id:material.id,node_ids:ids,catalogue_hash:hash};
    const index=next.findIndex(x=>x.material_id===material.id);
    if(index<0)next.push(row);else next[index]=row;
    if (!books.length) setAdding(true);
    const saved=await onSave(next);
    if(saved){batch.forget(material.id);setEditing(null);}
    return saved;
  };
  return <fieldset disabled={busy || batch.reading} aria-label="多教材与章节范围" className="mt-5 space-y-3">
    <div className="flex flex-wrap items-center justify-between gap-3"><h3 className="font-semibold">教材与考查章节{books.length ? `（${books.length}本）` : ''}</h3>
      {!!books.length && <button type="button" disabled={busy} onClick={()=>setAdding(value=>!value)} className="rounded-lg border px-3 py-2 text-sm">{adding?'收起添加列表':'添加教材'}</button>}
    </div>
    <ExamPresetPicker selected={selectedExamPreset(books)} onApply={async preset=>{
      if (await batch.save(preset.books)) setAdding(false);
    }}/>
    <p className="text-xs text-zinc-600">{books.length ? '点模板会替换当前教材及章节范围。' : '选择学科即可应用模板中的教材与章节。'}</p>
    {batch.message && <p role="alert" className="text-sm text-red-700">{batch.message}</p>}
    <p className="text-xs text-zinc-600">可组合相同学科的多本教材，每本分别勾选范围。父单元半选时，只包含勾选的子章节。</p>
    {!books.length && legacyMaterial && <div className="rounded-lg bg-amber-50 p-3 text-sm">此前单教材选择：{legacyMaterial.title}。原有单教材流程保留，保存勾选后需重新理解。
      <button type="button" disabled={busy} onClick={()=>setEditing(legacyMaterial)} className="ml-2 underline">为这本教材勾选章节</button></div>}
    {books.map((book,index)=><article key={book.material_id} className="rounded-xl border border-zinc-200 bg-white p-3">
      <div className="flex flex-wrap items-start justify-between gap-3"><div className="min-w-0"><p className="font-medium">{book.title}</p>
        <p className="mt-1 text-xs text-zinc-600">已勾选 {book.node_ids.length} 个目录项{index===0 ? ` · 考试对象：${book.dims?.zxxnj?.name || book.dims?.zxxxd?.name || '待确认'}` : ''}</p></div>
        <div className="flex flex-wrap gap-2 text-xs">
          <button type="button" disabled={busy} onClick={()=>setEditing(asMaterial(book))} className="rounded-lg border px-3 py-2">修改章节</button>
          {index>0 && <button type="button" disabled={busy} onClick={()=>void onSave([requests()[index],...requests().filter((_,i)=>i!==index)])} className="rounded-lg border px-3 py-2">设为考试对象</button>}
          <button type="button" disabled={busy} aria-label={`移除${book.title}`} onClick={()=>void onSave(requests().filter(x=>x.material_id!==book.material_id))} className="rounded-lg px-3 py-2 text-red-700 hover:bg-red-50">移除</button>
        </div>
      </div>
      <details className="mt-2"><summary className="cursor-pointer text-sm text-emerald-800">查看已选范围</summary><SelectedScopeTree nodes={book.selected_units}/></details>
    </article>)}
    {error && <p role="alert" className="text-sm text-red-700">{error}</p>}
    {(!books.length || adding) && <InlineTextbookSelector items={[]} chosen={null} loading={false} error="" busy={busy} query={query} onQuery={setQuery}
      batch={batch} onBatchSave={()=>{setAdding(true);void batch.save();}}
      onSearch={()=>{}} onRetry={()=>{}} onChoose={()=>{}} onApplyScope={apply} operationError={error}
      selectionForMaterial={id=>books.find(x=>x.material_id===id)?.node_ids || []}/>}
    {editing && <TextbookDirectoryDialog key={editing.id} material={editing} busy={busy} onChoose={()=>{}} onClose={()=>setEditing(null)}
      initialNodeIds={books.find(x=>x.material_id===editing.id)?.node_ids || []} onApplyScope={apply} operationError={error}/>}
  </fieldset>;
}
