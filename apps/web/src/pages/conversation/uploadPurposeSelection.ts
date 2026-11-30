import type { ConversationUploadPurposeSelection } from '../../types/conversation';

export type UploadPurpose = 'template' | 'supplementary';
type Choice = { purpose: UploadPurpose; explicit: boolean };
export const isDocument = (file: File) => /\.(pdf|docx?)$/i.test(file.name);
export const isImage = (file: File) => /\.(png|jpe?g)$/i.test(file.name);

const INSTRUCTION_NAME = /(?:说明|要求|大纲|细目|评分标准|参考答案)/;
const EXAM_NAME = /(?:试题|试卷|真题|模拟|检测|月考|期中|期末|开学|联考|学业水平|中考|高考)/;

/** Prefer a real exam paper; "试卷说明/考试大纲" style files are supplementary by default. */
export function preferredTemplate(files: File[]): File | undefined {
  const documents = files.filter(isDocument);
  if (documents.length <= 1) return documents[0];
  const instruction = (file: File) => INSTRUCTION_NAME.test(file.name);
  const exam = (file: File) => EXAM_NAME.test(file.name) && !instruction(file);
  return documents.find(exam) || documents.find(file => !instruction(file)) || documents[0];
}

export function reconcileUploadPurposes(files: File[], previous: Map<File, Choice>, hasReference = false) {
  const template = preferredTemplate(files.filter(file => {
    const choice = previous.get(file);
    return !(choice?.explicit && choice.purpose === 'supplementary');
  }));
  const hadDocument = [...previous.keys()].some(isDocument);
  return new Map(files.map(file => {
    const old = previous.get(file);
    if (old && (old.explicit || !template || hadDocument || !isImage(file))) return [file, old];
    const fallback = template ? (file === template ? 'template' : 'supplementary') : (hasReference ? 'supplementary' : 'template');
    return [file, { purpose: fallback, explicit: false }];
  }) as [File, Choice][]);
}

export function uploadPurposeReason(files: File[], indexes: number[], hasReference = false) {
  if (!indexes.length) return hasReference ? '' : '请至少选择一份参考卷；图片单独作为卷页时请选参考卷';
  if (new Set(indexes).size !== indexes.length || indexes.some(index => !Number.isInteger(index) || index < 0 || index >= files.length)) {
    return '附件用途已失效，请重新选择。';
  }
  const selected = indexes.map(index => files[index]);
  return (selected.length === 1 && isDocument(selected[0])) || selected.every(isImage) ? ''
    : '参考卷仅支持一份 PDF/DOC/DOCX，或多张图片；其余附件请选择补充资料。';
}

export function freezeUploadPurpose(files: File[], purpose?: ConversationUploadPurposeSelection, hasReference = false): ConversationUploadPurposeSelection {
  if (purpose?.structure_upload_indexes === undefined) return {};
  const indexes = [...purpose.structure_upload_indexes];
  if (!files.length && !indexes.length) return {};
  const reason = uploadPurposeReason(files, indexes, hasReference);
  if (reason) throw new Error(reason);
  return { structure_upload_indexes: indexes };
}
