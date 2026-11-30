export type QuestionStyle = 'scenario'|'inquiry'|'interdisciplinary'|'open_response';
export interface QuestionStyles { mode:'exclusive'|'overlap';items:{style:QuestionStyle;percent:number}[] }
export const PAPER_DELIVERY_LABELS = {
  separate: '试卷与答题卡分离',
  combined: '题卡合一',
  paper_only: '无需答题卡',
} as const;
export type PaperDeliveryMode = keyof typeof PAPER_DELIVERY_LABELS;
export interface PaperDelivery { mode:''|PaperDeliveryMode;answer_template_id:string|null;combined_reference_id:string|null }
export interface FrozenPaperDelivery {
  mode: PaperDeliveryMode;
  combined_reference_id: string | null;
  answer_template: {asset_id:string} | null;
}
export function hasSeparateAnswerSheet(mode?: PaperDeliveryMode) {
  return mode !== 'combined' && mode !== 'paper_only';
}
export interface AnswerTemplate {id:string;name:string;sha256:string;status:string;download_url:string}
export const QUESTION_STYLES: Record<QuestionStyle,string> = {scenario:'情景应用',inquiry:'探究推理',interdisciplinary:'跨学科综合',open_response:'开放表达'};
