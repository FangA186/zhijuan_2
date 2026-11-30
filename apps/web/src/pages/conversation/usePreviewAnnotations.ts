import { useEffect, useState } from 'react';
import type { DraftPaper } from '../../types/draftPaper';
import { annotationRequest, type PreviewAnnotation } from './previewAnnotations';
function read(key: string): PreviewAnnotation[] {
  try {
    const value: unknown = JSON.parse(sessionStorage.getItem(key) || '[]');
    return Array.isArray(value) ? value.filter(n => typeof n?.id === 'string' && typeof n?.source === 'string'
      && Number.isInteger(n.revision) && Number.isInteger(n.page) && n.page > 0 && typeof n.comment === 'string'
      && typeof n.quote === 'string' && Array.isArray(n.nodeIds) && n.nodeIds.every((id:unknown)=>typeof id === 'string')
      && ['content','document'].includes(n.scope) && n.box && ['x','y','width','height'].every(k=>Number.isFinite(n.box[k]) && n.box[k]>=0 && n.box[k]<=1)).slice(0,8) : [];
  } catch { return []; }
}
export function usePreviewAnnotations(session: string, paper: DraftPaper) {
  const key = 'paper-annotations:' + session;
  const [saved,setSaved] = useState(()=>({key, notes:read(key)}));
  const notes = saved.key === key ? saved.notes : [];
  const [enabled,setEnabled] = useState(false), [source,setSource] = useState('');
  const [active,setActive] = useState(''), [storageError,setStorageError] = useState('');
  const [locateTick,setLocateTick] = useState(0);
  const revision = paper.content?.revision || 0;
  useEffect(()=>{if(saved.key!==key){setSaved({key,notes:read(key)});setEnabled(false);setActive('');}},[key]);
  const change = (next: PreviewAnnotation[]) => {
    setSaved({key,notes:next});
    try {sessionStorage.setItem(key,JSON.stringify(next));setStorageError('');}
    catch {setStorageError('浏览器未能暂存批注，请在离开前提交。');}
  };
  const add = (note: Omit<PreviewAnnotation,'id'|'revision'|'comment'|'scope'>) => {
    if (notes.length >= 8) return;
    const id = crypto.randomUUID();
    change([...notes,{...note,id,revision,comment:'',scope:note.nodeIds.length?'content':'document'}]);setActive(id);
    requestAnimationFrame(()=>{const field=document.getElementById('annotation-comment-'+id);field?.focus({preventScroll:true});if(window.innerWidth<900)field?.scrollIntoView({block:'center'});});
  };
  return {notes,enabled,setEnabled,source,setSource,active,setActive:(id:string)=>{setActive(id);setLocateTick(t=>t+1);},locateTick,revision,add,storageError,
    update:(id:string,patch:Partial<Pick<PreviewAnnotation,'comment'|'scope'>>)=>change(notes.map(n=>n.id===id?{...n,...patch}:n)),
    remove:(id:string)=>change(notes.filter(n=>n.id!==id)), clear:()=>change([]),
    request:annotationRequest(notes,revision,source,paper)};
}
export type PreviewAnnotations = ReturnType<typeof usePreviewAnnotations>;
