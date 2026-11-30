import type { DraftPaper } from '../../types/draftPaper';
import type { WorkbenchSnapshot } from '../../types/conversation';
import { preparationState } from './preparationState';
export const sixSteps=['教材与要求','考试设置','AI 出题','初稿编辑','定稿下载'];
export function sixStepAvailable(index:number,snapshot:WorkbenchSnapshot,paper:DraftPaper|null,settingsDirty=false,paperListTotal=0) {
 if(index===0)return true;
 if(index===1)return preparationState(snapshot,paperListTotal).ready;
 if(index===2)return !preparationState(snapshot,paperListTotal).pending&&!preparationState(snapshot,paperListTotal).unsuccessful&&!!paper?.setup&&!paper.setup.stale&&!settingsDirty;
 return !!paper?.content;
}
export function actualSixStep(snapshot:WorkbenchSnapshot,paper:DraftPaper|null,paperListTotal=0) {
 const preparation=preparationState(snapshot,paperListTotal);
 if(preparation.preparing&&!preparation.ready)return 0;
 const setup=paper?.setup;
 if(setup?.stale&&!paper?.content)return 1;
 if(setup&&!setup.generated_content_revision)return setup.stale?1:2;
 if(snapshot.draft_first?.confirmation_id)return 4;
 if(paper?.content)return 3;
 return sixStepAvailable(1,snapshot,paper,false,paperListTotal)?1:0;
}
export function restoreSixStep(saved:string|null,legacy:string|null,actual:number,available:(n:number)=>boolean) {
 const rawSaved=saved!==null?Number(saved):null;
 const mappedSaved=rawSaved===5?4:rawSaved;
 const candidate=mappedSaved!==null?mappedSaved:legacy!==null?({0:0,1:1,2:3,3:4,4:3} as Record<number,number>)[Number(legacy)]:actual;
 return Number.isInteger(candidate)&&candidate>=0&&candidate<sixSteps.length&&available(candidate)?candidate:actual;
}
