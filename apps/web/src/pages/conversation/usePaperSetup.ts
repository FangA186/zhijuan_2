import { useEffect,useRef,useState } from 'react';
import type { WorkbenchSnapshot } from '../../types/conversation';
import type { DraftPaper } from '../../types/draftPaper';
import { PAPER_DELIVERY_LABELS, QUESTION_STYLES, type PaperDelivery,type QuestionStyles } from '../../types/paperSetup';
export interface ListeningConfig { sentence_read_count?: number; dialogue_read_count?: number; passage_read_count?: number }
export function usePaperSetup(snapshot:WorkbenchSnapshot,paper:DraftPaper|null,includeStyles=true) {
  const key='paper-setup:'+snapshot.session_id;
  const templateId = snapshot.answer_sheet_template?.id ?? null;
  const makeDelivery = (mode: PaperDelivery['mode'], combinedReferenceId: string | null): PaperDelivery => ({
    mode,
    answer_template_id: mode === 'paper_only' ? null : templateId,
    combined_reference_id: mode === 'combined' ? combinedReferenceId : null,
  });
  const fallback=()=>{
    const saved=(paper?.setup?.values.paper_delivery || snapshot.material_understanding?.values.paper_delivery || paper?.spec.paper_delivery) as Partial<PaperDelivery>|undefined;
    const listening=(paper?.setup?.values.listening_config
      || (paper?.spec as {listening_config?:ListeningConfig}|null|undefined)?.listening_config || {}) as ListeningConfig;
    return {styles:(paper?.spec.question_styles as QuestionStyles)||{mode:'exclusive',items:[]} as QuestionStyles,
      delivery:makeDelivery(saved?.mode||(snapshot.material_understanding?'':'separate'),saved?.combined_reference_id??null),
      listening_config:listening};
  };
  const cachedManual=()=>{try{const cached=JSON.parse(sessionStorage.getItem(key)||'null');return cached?.manual===true||(!snapshot.material_understanding&&!!cached&&cached.manual!==false);}catch{return false;}};
  const pristine=useRef(!cachedManual());
  const [value,setValue]=useState(()=>{
    try {
      const cached=JSON.parse(sessionStorage.getItem(key)||'null');
      if(!cachedManual() || !cached || !Array.isArray(cached.styles?.items) || !['',...Object.keys(PAPER_DELIVERY_LABELS)].includes(cached.delivery?.mode))return fallback();
      if(cached.styles.items.some((i:{style:string;percent:number})=>!(i.style in QUESTION_STYLES)||!Number.isInteger(i.percent)||i.percent<1||i.percent>100))return fallback();
      const listening=cached.listening_config as ListeningConfig|undefined;
      if(listening && (typeof listening!=='object'||Object.values(listening).some(v=>!Number.isInteger(v)||v<1||v>3)))return fallback();
      return {...cached,styles:{mode:'exclusive',items:cached.styles.items},
        delivery:makeDelivery(cached.delivery.mode,cached.delivery.combined_reference_id??null)};
    }catch{return fallback();}
  });
  useEffect(()=>{if(pristine.current && (paper || snapshot.material_understanding))setValue(fallback());},[paper?.spec,paper?.setup?.setup_id,snapshot.material_understanding?.id]);
  useEffect(()=>{sessionStorage.setItem(key,JSON.stringify({...value,manual:!pristine.current}));},[key,value]);
  const reference=[...snapshot.files].reverse().find(f=>f.kind==='original'&&f.source_purpose!=='supplementary'
    &&(snapshot.material_understanding||f.template_id===(snapshot.structure?.template_id||snapshot.mineru_outline?.template_id))&&f.status==='READY');
  const styles=value.styles as QuestionStyles;
  const delivery=makeDelivery(value.delivery.mode,value.delivery.combined_reference_id);
  const listeningConfig=(value.listening_config||{}) as ListeningConfig;
  const total=styles.items.reduce((n,i)=>n+i.percent,0);
  const blocked=[...(!delivery.mode?['选择作答方式']:[]),...(includeStyles&&styles.mode==='exclusive'&&total>100?['风格占比合计不超过100%']:[]),
    ...(delivery.mode==='combined'&&(!reference||delivery.combined_reference_id!==reference.id)?['上传题卡合一参考卷并确认该文件']:[])];
  const saved=fallback();
  const dirty=JSON.stringify(delivery)!==JSON.stringify(saved.delivery)||(includeStyles&&JSON.stringify(styles)!==JSON.stringify(saved.styles))
    ||Object.keys(listeningConfig).length>0&&JSON.stringify(listeningConfig)!==JSON.stringify(saved.listening_config);
  return {dirty,styles,delivery,reference,total,blocked,
    setStyles:(styles:QuestionStyles)=>{pristine.current=false;setValue((v:ReturnType<typeof fallback>)=>({...v,styles}));},
    setDelivery:(delivery:PaperDelivery)=>{pristine.current=false;setValue((v:ReturnType<typeof fallback>)=>({...v,delivery:makeDelivery(delivery.mode,delivery.combined_reference_id)}));},
    setListeningConfig:(listening:ListeningConfig)=>{pristine.current=false;setValue((v:ReturnType<typeof fallback>)=>({...v,listening_config:listening}));},
    listeningConfig,
    values:{question_styles:styles,paper_delivery:delivery,...(Object.keys(listeningConfig).length?{listening_config:listeningConfig}:{})}};
}
export type PaperSetup = ReturnType<typeof usePaperSetup>;
