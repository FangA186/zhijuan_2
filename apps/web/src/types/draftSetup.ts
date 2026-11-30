export interface StyleItem {style:string;label?:string;description?:string;percent:number}
export interface StyleMix {mode:'exclusive';items:StyleItem[]}
export interface StyleAdvice {job_id:string;status:string;prompt:string;suggestion:{summary:string;styles:StyleMix}|null;error?:string|null}
export interface DraftSetup {
 setup_id:string;values:Record<string,unknown>;saved_at:string;stale:boolean;region_label?:string;
 accepted_advice_id?:string|null;style_decision:'pending'|'adopted'|'unrestricted';accepted_styles:StyleMix;advice:StyleAdvice|null;
 generation_job_id:string|null;generated_content_revision:number|null;
}
