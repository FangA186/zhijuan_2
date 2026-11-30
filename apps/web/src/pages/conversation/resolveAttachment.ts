import type { WorkbenchFile, WorkbenchSnapshot } from '../../types/conversation';

type Attachment = { asset_id?: string; id?: string; name?: string };

export function resolveAttachment(att: Attachment, index: number, snapshot: WorkbenchSnapshot | null): WorkbenchFile {
  const id = att.asset_id || att.id;
  const files = snapshot?.files || [];
  // An explicit identity must never fall back to an older file sharing its name.
  const candidates = id ? files.filter(file => file.id === id)
    : files.filter(file => Boolean(att.name) && file.name === att.name);
  if (candidates.length === 1) return candidates[0];
  const name = att.name || `附件_${index + 1}`;
  const ext = name.split('.').pop()?.toLowerCase() || '';
  const mediaType = ['png', 'jpg', 'jpeg', 'webp', 'gif'].includes(ext)
    ? `image/${ext === 'jpg' ? 'jpeg' : ext}` : ext === 'docx'
      ? 'application/vnd.openxmlformats-officedocument.wordprocessingml.document' : 'application/pdf';
  // Missing or ambiguous registration gives no preview/download or invented readiness.
  return { id: id || `att_${index}`, name, kind: 'original', status: 'PENDING',
    media_type: mediaType, version: null };
}
