import type { ConversationMessage, WorkbenchFile, WorkbenchSnapshot } from '../../types/conversation';
export type InlineFile = { asset_id: string; name: string; media_type?: string; source_purpose?: 'template' | 'supplementary' };
export type MessagePart = { text: string; file?: InlineFile };

export function messageInlineFiles(message: ConversationMessage) {
  const references = message.file_references || [];
  const names = references.map(file => ({ file, name: file.mention_name || file.name }))
    .filter(item => item.name).sort((a, b) => b.name.length - a.name.length);
  const uniqueNames = names.filter(item => new Set(names.filter(other => other.name === item.name).map(other => other.file.asset_id)).size === 1);
  const used = new Set<string>(), parts: MessagePart[] = [];
  let start = 0, cursor = 0;
  while (cursor < message.text.length) {
    const matched = message.text[cursor] === '@' ? uniqueNames.find(item => message.text.startsWith('@' + item.name, cursor)) : undefined;
    if (!matched) { cursor++; continue; }
    if (start < cursor) parts.push({ text: message.text.slice(start, cursor) });
    const text = '@' + matched.name;
    parts.push({ text, file: { ...matched.file, name: matched.name } });
    used.add(matched.file.asset_id); cursor += text.length; start = cursor;
  }
  if (start < message.text.length) parts.push({ text: message.text.slice(start) });
  const trailing: InlineFile[] = [];
  for (const file of references) {
    if (!used.has(file.asset_id)) { trailing.push({ ...file, name: file.mention_name || file.name }); used.add(file.asset_id); }
  }
  for (const attachment of message.attachments || []) {
    if (!used.has(attachment.asset_id)) { trailing.push(attachment); used.add(attachment.asset_id); }
  }
  return { parts, trailing };
}

export function registeredInlineFile(file: InlineFile, snapshot: WorkbenchSnapshot): WorkbenchFile | undefined {
  return snapshot.files.find(item => item.id === file.asset_id && item.kind === 'original' && item.status === 'READY'
    && (!item.session_id || item.session_id === snapshot.session_id)
    && (!item.exam_id || item.exam_id === snapshot.exam_id));
}
