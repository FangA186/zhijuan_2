import type { ConversationUploadPurposeSelection, ConversationFileReferences, WorkbenchSnapshot } from '../../types/conversation';
import type { UserRole } from '../../types/workbench';
import { freezeUploadPurpose } from './uploadPurposeSelection';
import { stableAttachment, unreadableAttachment } from './pendingAttachmentBytes';
import { api } from '../../lib/api';

type Mutate = (kind: string, signature: string, operation: (key: string) => Promise<WorkbenchSnapshot>) => Promise<boolean>;
interface Draft {
  snapshot: WorkbenchSnapshot; text: string; files: File[]; role: UserRole;
  refs: ConversationFileReferences; uploadPurpose?: ConversationUploadPurposeSelection; mutate: Mutate; error: (message: string) => void;
}

export function validatedReferences(snapshot: WorkbenchSnapshot, files: File[], refs: ConversationFileReferences) {
  const ids = [...(refs.referenced_file_ids || [])];
  const indexes = [...(refs.referenced_upload_indexes || [])];
  if (ids.length + indexes.length > 10 || new Set(ids).size !== ids.length || new Set(indexes).size !== indexes.length) {
    throw new Error('最多引用 10 个不同的文件，请重新选择。');
  }
  if (indexes.some(index => !Number.isInteger(index) || index < 0 || index >= files.length)) {
    throw new Error('引用的附件已被移除，请重新选择。');
  }
  if (ids.some(id => !snapshot.files.some(file => file.id === id && file.kind === 'original' && file.status === 'READY'
      && (!file.session_id || file.session_id === snapshot.session_id)
      && (!file.exam_id || file.exam_id === snapshot.exam_id)))) {
    throw new Error('引用文件不属于当前会话或已不可用，请重新选择。');
  }
  return { ...(ids.length ? { referenced_file_ids: ids } : {}),
    ...(indexes.length ? { referenced_upload_indexes: indexes } : {}) };
}

export async function sendConversationDraft(draft: Draft): Promise<boolean> {
  const { snapshot, role, mutate, error } = draft;
  let files = [...draft.files];
  let purpose: ConversationUploadPurposeSelection;
  const text = draft.text.trim();
  let refs: ConversationFileReferences;
  const hasReference = snapshot.files.some(file => file.kind === 'original' && file.source_purpose === 'template' && file.status === 'READY');
  try { refs = validatedReferences(snapshot, files, draft.refs); purpose = freezeUploadPurpose(files, draft.uploadPurpose, hasReference); }
  catch (cause) { error(cause instanceof Error ? cause.message : '文件引用无效'); return false; }
  if (files.length) {
    if (!snapshot.capabilities?.can_upload) return false;
    if (files.length > 10 || files.some(file => file.size > 50 * 1024 * 1024 || !/\.(pdf|docx?|png|jpe?g)$/i.test(file.name))) {
      error('附件仅支持 PDF、DOC、DOCX、PNG、JPEG，最多 10 个，单个文件不超过 50 MB。'); return false;
    }
    if (files.reduce((total, file) => total + file.size, 0) > 50 * 1024 * 1024) {
      error('单次附件总大小不能超过 50 MB。'); return false;
    }
    let fingerprints: string[];
    try {
      files = await Promise.all(files.map(stableAttachment));
      fingerprints = await Promise.all(files.map(async file => {
        const bytes = await file.arrayBuffer().catch(() => { throw Error(unreadableAttachment(file)); });
        if (!bytes.byteLength || bytes.byteLength !== file.size) throw Error(unreadableAttachment(file));
        if (!globalThis.crypto?.subtle) throw Error('附件校验需要安全连接，请通过 localhost 或 HTTPS 打开工作台。');
        const digest = await crypto.subtle.digest('SHA-256', bytes)
          .catch(() => { throw Error('无法校验附件「' + file.name + '」，请重试。'); });
        return `${file.name}:${Array.from(new Uint8Array(digest), byte => byte.toString(16).padStart(2, '0')).join('')}`;
      }));
    } catch (cause) { error(cause instanceof Error ? cause.message : '附件读取失败，请重新添加文件。'); return false; }
    const hasRefs = Object.keys(refs).length > 0;
    if (hasReference && !purpose.structure_upload_indexes?.length) {
      return mutate('supplementary', JSON.stringify([snapshot.session_id, fingerprints, text]),
        key => api.uploadSupplementaryWorkbenchFiles(snapshot.session_id, files, snapshot.version, key, text));
    }
    return mutate('upload', JSON.stringify([snapshot.session_id, fingerprints, text, ...(hasRefs ? [refs] : []), ...(purpose.structure_upload_indexes ? [purpose] : [])]),
      key => purpose.structure_upload_indexes ? api.uploadWorkbenchFiles(snapshot.session_id, files, snapshot.version, key, text, refs, purpose)
        : hasRefs ? api.uploadWorkbenchFiles(snapshot.session_id, files, snapshot.version, key, text, refs)
        : api.uploadWorkbenchFiles(snapshot.session_id, files, snapshot.version, key, text));
  }
  if (!text || !snapshot.capabilities?.can_message) return false;
  const ids = refs.referenced_file_ids;
  if (snapshot.workflow_mode === 'draft_first_v1') return mutate('save-requirements',JSON.stringify([snapshot.session_id,snapshot.version,text,ids]),
    key=>api.saveDraftRequirements(snapshot.session_id,snapshot.version,text,ids||[],key));
  return mutate('message', `${snapshot.session_id}:${draft.text}${ids?.length ? ':' + JSON.stringify(ids) : ''}`,
    key => api.sendWorkbenchMessage(snapshot.session_id, {
      message_id: key, target_version: snapshot.version, text, role,
      ...(ids?.length ? { referenced_file_ids: ids } : {}),
    }));
}
