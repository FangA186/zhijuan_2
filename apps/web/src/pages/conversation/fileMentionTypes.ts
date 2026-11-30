import type { ConversationFileReferences } from '../../types/conversation';
export type FileMentionReferences = ConversationFileReferences;
export interface FileMentionDraft { text: string; refs: FileMentionReferences }
export interface FileMentionOption {
  key: string; name: string; mediaType: string; group: 'pending' | 'uploaded';
  pendingFile?: File; uploadedId?: string;
}
export interface FileMentionEditorHandle {
  getDraft(): FileMentionDraft; openMenu(): void; focus(): void; isComposing(): boolean;
}
