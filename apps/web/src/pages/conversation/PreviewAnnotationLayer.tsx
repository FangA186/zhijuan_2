import { useEffect, useRef, useState, type RefObject } from 'react';
import { createPortal } from 'react-dom';
import type { DraftPaper } from '../../types/draftPaper';
import { normalizedBox, type AnnotationBox } from './previewAnnotations';
import { bindPreviewAnnotationTargets, paragraphOwnText, unbindPreviewAnnotationTargets } from './previewAnnotationBind';
import type { PreviewAnnotations } from './usePreviewAnnotations';
type Region = {page:HTMLElement; box:AnnotationBox};
const TARGET_SELECTOR = '[data-annotation-nodes],[data-annotation-block]';
export function PreviewAnnotationLayer({host,source,annotations:a,paper,disabled,ready}:{
  host:RefObject<HTMLDivElement|null>;source:string;annotations:PreviewAnnotations;paper:DraftPaper;disabled:boolean;ready:boolean;
}) {
  const [pages,setPages]=useState<HTMLElement[]>([]), [drawing,setDrawing]=useState<Region|null>(null);
  const latest=useRef(a);latest.current=a;
  const enabled=a.enabled&&!disabled&&a.notes.length<8;
  useEffect(()=>{
    const root=host.current;
    if(!root||!ready)return;
    const pageList=Array.from(root.querySelectorAll<HTMLElement>('section.final-doc'));
    setPages(pageList);
    const marked = bindPreviewAnnotationTargets(root, pageList, paper, enabled);
    for(const page of pageList){page.classList.toggle('annotation-enabled',enabled);page.style.position='relative';}
    let start:{x:number;y:number;page:HTMLElement;target:HTMLElement;pointer:number}|null=null;
    const capture=(page:HTMLElement,box:AnnotationBox,target?:HTMLElement)=>{
      const rect=page.getBoundingClientRect();
      const touched=target?[target]:Array.from(page.querySelectorAll<HTMLElement>(TARGET_SELECTOR)).filter(el=>{
        const r=el.getBoundingClientRect();
        return r.right>rect.left+box.x*rect.width&&r.left<rect.left+(box.x+box.width)*rect.width
          &&r.bottom>rect.top+box.y*rect.height&&r.top<rect.top+(box.y+box.height)*rect.height;
      });
      const nodeIds=[...new Set(touched.flatMap(el=>JSON.parse(el.dataset.annotationNodes||'[]') as string[]))];
      const quote=touched.map(el=>paragraphOwnText(el)).filter(Boolean).join('\n').slice(0,500);
      latest.current.add({source,page:pageList.indexOf(page)+1,box,nodeIds,quote});
    };
    const down=(e:PointerEvent)=>{
      if(!enabled||e.button!==0)return;
      const target=e.target as HTMLElement,page=target.closest<HTMLElement>('section.final-doc');
      if(!page||target.closest('.annotation-mark'))return;
      e.preventDefault();start={x:e.clientX,y:e.clientY,page,target,pointer:e.pointerId};root.setPointerCapture(e.pointerId);
    };
    const move=(e:PointerEvent)=>{if(start)setDrawing({page:start.page,box:normalizedBox(start,{x:e.clientX,y:e.clientY},start.page.getBoundingClientRect())});};
    const up=(e:PointerEvent)=>{
      if(!start)return;
      const s=start;start=null;setDrawing(null);if(root.hasPointerCapture(e.pointerId))root.releasePointerCapture(e.pointerId);
      const rect=s.page.getBoundingClientRect(),clicked=Math.hypot(e.clientX-s.x,e.clientY-s.y)<5;
      const target=clicked?s.target.closest<HTMLElement>(TARGET_SELECTOR):null;
      const r=target?.getBoundingClientRect();
      const box=r?normalizedBox({x:r.left,y:r.top},{x:r.right,y:r.bottom},rect)
        :normalizedBox(s,{x:clicked?s.x+24:e.clientX,y:clicked?s.y+24:e.clientY},rect);
      capture(s.page,box,target||undefined);
    };
    const cancel=()=>{start=null;setDrawing(null);};
    const key=(e:KeyboardEvent)=>{
      if(e.key==='Escape'){cancel();latest.current.setEnabled(false);return;}
      const el=(e.target as HTMLElement).closest<HTMLElement>(TARGET_SELECTOR);
      if(!enabled||!el||!['Enter',' '].includes(e.key))return;
      const page=el.closest<HTMLElement>('section.final-doc');if(!page)return;
      e.preventDefault();const r=el.getBoundingClientRect();
      capture(page,normalizedBox({x:r.left,y:r.top},{x:r.right,y:r.bottom},page.getBoundingClientRect()),el);
    };
    root.addEventListener('pointerdown',down);root.addEventListener('pointermove',move);root.addEventListener('pointerup',up);
    root.addEventListener('pointercancel',cancel);root.addEventListener('keydown',key);
    return()=>{
      root.removeEventListener('pointerdown',down);root.removeEventListener('pointermove',move);root.removeEventListener('pointerup',up);
      root.removeEventListener('pointercancel',cancel);root.removeEventListener('keydown',key);
      unbindPreviewAnnotationTargets(marked);
      for(const page of pageList)page.classList.remove('annotation-enabled');
    };
  },[host,ready,source,enabled,paper.content?.revision]);
  useEffect(()=>{
    const note=a.notes.find(n=>n.id===a.active&&n.source===source&&n.revision===a.revision);
    if(note)pages[note.page-1]?.querySelector<HTMLElement>(`[data-mark-id="${note.id}"]`)?.scrollIntoView({block:'nearest',inline:'nearest'});
  },[a.locateTick,source]);
  const style=(box:AnnotationBox)=>({left:box.x*100+'%',top:box.y*100+'%',width:box.width*100+'%',height:box.height*100+'%'});
  return <>{pages.map((page,index)=>createPortal(<>
    {a.notes.filter(n=>n.source===source&&n.revision===a.revision&&n.page===index+1).map(n=><button key={n.id} type="button" data-mark-id={n.id}
      className={'annotation-mark'+(n.id===a.active?' is-active':'')} style={style(n.box)} aria-label={`查看批注${a.notes.indexOf(n)+1}`} onClick={()=>a.setActive(n.id)}>
      <span>{a.notes.indexOf(n)+1}</span></button>)}
    {drawing?.page===page&&<div className="annotation-drawing" style={style(drawing.box)}/>}
  </>,page))}</>;
}
