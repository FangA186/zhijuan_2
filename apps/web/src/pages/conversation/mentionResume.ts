import type { FileMentionOption } from './fileMentionTypes';
import { createMentionChip, MENTION_ATTRIBUTE, readMentionDraft } from './fileMentionDOM';

interface Mention { start:number; name:string; uploadedId?:string; fileIndex:number }
const key = (session:string) => 'workbench-mentions:' + session;

export function saveMentionPositions(root:HTMLElement, session:string, options:FileMentionOption[], files:File[]) {
  const text = readMentionDraft(root,options,files).text;
  const positions:Mention[] = [];
  for (const chip of root.querySelectorAll('['+MENTION_ATTRIBUTE+']')) {
    const option = options.find(o=>o.key===chip.getAttribute(MENTION_ATTRIBUTE));
    if (!option) continue;
    const prefix = root.ownerDocument.createRange();
    prefix.selectNodeContents(root);
    prefix.setEndBefore(chip);
    const container = root.ownerDocument.createElement('div');
    container.append(prefix.cloneContents());
    positions.push({start:readMentionDraft(container,options,files).text.length,name:option.name,
      uploadedId:option.uploadedId,fileIndex:option.pendingFile ? files.indexOf(option.pendingFile) : -1});
  }
  if (positions.length) sessionStorage.setItem(key(session),JSON.stringify({text,positions}));
  else sessionStorage.removeItem(key(session));
}
export function restoreMentionPositions(root:HTMLElement,session:string,text:string,options:FileMentionOption[],
  files:File[],changed:()=>void,canRemove:()=>boolean) {
  const value = sessionStorage.getItem(key(session));
  if (!value) return;
  sessionStorage.removeItem(key(session));
  const saved = JSON.parse(value) as {text:string;positions:Mention[]};
  if (saved.text!==text) return;
  const result = document.createDocumentFragment();
  let offset=0;
  for (const pos of saved.positions) {
    const option=options.find(o=>pos.uploadedId ? o.uploadedId===pos.uploadedId : files[pos.fileIndex] && files[pos.fileIndex]===o.pendingFile);
    if (!option || option.name!==pos.name || pos.start<offset || !text.startsWith('@'+pos.name,pos.start)) continue;
    result.append(text.slice(offset,pos.start),createMentionChip(option,changed,canRemove));
    offset=pos.start+pos.name.length+1;
  }
  result.append(text.slice(offset));
  root.replaceChildren(result);
}
