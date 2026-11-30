import { useRef, useState } from 'react';
import { reconcileUploadPurposes, uploadPurposeReason, type UploadPurpose } from './uploadPurposeSelection';

export function useUploadPurposes(files: File[], hasReference = false, restoredTemplates?: number[]) {
  const choices = useRef<ReturnType<typeof reconcileUploadPurposes>>(new Map(restoredTemplates ? files.map((file,i)=>[file,{purpose:restoredTemplates.includes(i)?'template':'supplementary',explicit:true}]) : []));
  const [, refresh] = useState(0);
  choices.current = reconcileUploadPurposes(files, choices.current, hasReference);
  const indexes = files.flatMap((file, index) => choices.current.get(file)?.purpose === 'template' ? [index] : []);
  return {
    markWebSupplement: (file: File) => choices.current.set(file, { purpose: 'supplementary', explicit: true }),
    markLibraryTemplate: (file: File) => choices.current.set(file, { purpose: 'template', explicit: true }),
    uploadPurposeForFile: (file: File) => choices.current.get(file)?.purpose || 'supplementary',
    setUploadPurpose: (file: File, purpose: UploadPurpose) => {
      if (!files.includes(file)) return;
      choices.current.set(file, { purpose, explicit: true }); refresh(value => value + 1);
    },
    uploadPurpose: { structure_upload_indexes: indexes },
    uploadPurposeReason: files.length ? uploadPurposeReason(files, indexes, hasReference) : '',
  };
}
