import { useEffect, useState } from 'react';
import { useUploadPurposes } from './useUploadPurposes';
import type { UserRole } from '../../types/workbench';

interface BufferState {
  session: string; files: File[]; templates: number[];
}
// The browser history entry belongs to this tab and this session URL.
// Only unsent inputs are stored. Reloading never invokes a submission.
function restoredBuffer(): BufferState | undefined {
  const draft = history.state?.composer;
  const id = new URLSearchParams(location.search).get('session');
  return id && draft?.session === id &&
    Array.isArray(draft.files) && draft.files.every((f:unknown)=>f instanceof File) &&
    Array.isArray(draft.templates) ? draft : undefined;
}

export function useComposerResume(session:string|undefined, hasReference:boolean, report:(message:string)=>void) {
  const [saved] = useState(restoredBuffer);
  const [text,setText] = useState(()=>sessionStorage.getItem('composer-text:' + new URLSearchParams(location.search).get('session')) || '');
  const [files,setFiles] = useState<File[]>(saved?.files || []);
  const purposes = useUploadPurposes(files,hasReference,saved?.templates);
  const templateIndexes = JSON.stringify(purposes.uploadPurpose.structure_upload_indexes);
  useEffect(()=>{
    if (!session) return;
    const key = 'composer-text:' + session;
    if (text) sessionStorage.setItem(key,text);
    else sessionStorage.removeItem(key);
  },[session,text]);
  useEffect(()=>{
    if (!session) return;
    try {
      const state = {...history.state};
      if (files.length) state.composer = {session,files,templates:JSON.parse(templateIndexes)};
      else if (state.composer) delete state.composer;
      else return;
      history.replaceState(state,'');
    } catch {
      report('当前浏览器无法暂存附件。请在刷新前发送或重新选择文件。');
    }
  },[session,files,templateIndexes,report]);
  return {text,setText,files,setFiles,purposes};
}
export function useWorkbenchRole() {
  // 角色切换入口已移除：工作台固定为教师视图，旧的只读选择不再残留。
  const [role,setRole] = useState<UserRole>('teacher');
  useEffect(()=>{sessionStorage.setItem('workbench-role','teacher')},[]);
  return [role,setRole] as const;
}
