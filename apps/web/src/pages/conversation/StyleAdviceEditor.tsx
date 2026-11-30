import { useEffect,useState } from 'react';
import type { DraftSetup,StyleMix } from '../../types/draftSetup';
import type { useDraftPaper } from './useDraftPaper';
import { WorkbenchDialog } from './WorkbenchDialog';
export function StyleAdviceEditor({setup,draft,open,onClose,onRefine}:{setup:DraftSetup;draft:ReturnType<typeof useDraftPaper>;open:boolean;onClose:()=>void;onRefine:(text:string,styles:StyleMix)=>void}) {
 const suggestion=setup.advice?.suggestion;
 const initial=setup.style_decision==='adopted'&&setup.accepted_advice_id===setup.advice?.job_id?setup.accepted_styles:suggestion?.styles||setup.accepted_styles;
 const [styles,setStyles]=useState<StyleMix>(initial);
 const [refine,setRefine]=useState('');
 useEffect(()=>{setStyles(initial);},[setup.advice?.job_id,suggestion,setup.accepted_styles]);
 const duplicateNames=new Set(styles.items.map(i=>i.label?.trim())).size!==styles.items.length;
 const total=styles.items.reduce((n,i)=>n+i.percent,0),invalid=duplicateNames||total>100||styles.items.some(i=>!i.label?.trim()||!Number.isInteger(i.percent)||i.percent<1||i.percent>100);
 const change=(index:number,patch:Partial<StyleMix['items'][number]>)=>setStyles({...styles,items:styles.items.map((i,n)=>n===index?{...i,...patch}:i)});
 return <WorkbenchDialog title="AI风格建议" className="six-style-dialog" open={open} close={onClose}>
  <header><h2>AI 风格建议</h2><button data-dismiss aria-label="关闭风格建议">关闭</button></header><p>{suggestion?.summary||'调整风格名称、说明和比例，采用后用于出题。'}</p>
  <fieldset disabled={draft.readOnly||draft.busy||setup.stale}>
   {styles.items.map((item,index)=><div className="six-style-edit-row" key={item.style}>
    <label>风格名称<input aria-label={`风格${index+1}名称`} maxLength={40} value={item.label||item.style} onChange={e=>change(index,{label:e.target.value})}/></label>
    <label>占比<input aria-label={`风格${index+1}占比`} type="number" min={1} max={100} value={item.percent} onChange={e=>change(index,{percent:Number(e.target.value)})}/>%</label>
    <label className="six-style-definition">具体要求<textarea aria-label={`风格${index+1}说明`} maxLength={300} rows={2} value={item.description||''} onChange={e=>change(index,{description:e.target.value})}/></label>
    <button onClick={()=>setStyles({...styles,items:styles.items.filter((_,i)=>i!==index)})}>移除此风格</button>
   </div>)}
   <div className="six-inline"><button disabled={styles.items.length>=8} onClick={()=>setStyles({...styles,items:[...styles.items,{style:'custom_'+crypto.randomUUID().replaceAll('-','').slice(0,12),label:'',description:'',percent:10}]})}>＋ 添加其他风格</button><span>已分配 {total}% · 剩余 {Math.max(0,100-total)}% 不限定风格</span></div>
   {invalid&&<p role="alert">请填写不重复的风格名称及1至100的整数比例，合计不能超过100%。</p>}
   <label className="six-refine">还想怎么调整？<textarea aria-label="继续调整风格" maxLength={3000} rows={2} value={refine} onChange={e=>setRefine(e.target.value)} placeholder="例如：多一些材料分析，不要太长的情境"/></label>
   <button disabled={!refine.trim()||invalid} onClick={()=>{onRefine(refine,styles);onClose();}}>发送调整要求</button>
  </fieldset>
  {draft.error&&<p role="alert" className="draft-error">{draft.error}</p>}
  <footer><button disabled={draft.readOnly||draft.busy} onClick={async()=>{if(await draft.chooseStyles(setup.setup_id,null,null,true))onClose();}}>本次不限风格</button>
   <button className="six-primary" disabled={draft.readOnly||draft.busy||invalid||setup.stale||setup.advice?.status!=='COMPLETED'} onClick={async()=>{if(await draft.chooseStyles(setup.setup_id,setup.advice!.job_id,styles))onClose();}}>采用这份搭配</button></footer>
 </WorkbenchDialog>;
}
