// A file picker can point at a temporary download or a document still open in WPS.
// Start reading while that handle is valid. Keep the original File for mentions and purpose choices.
const snapshots = new WeakMap<File, Promise<File | null>>();

export function stageAttachmentBytes(current: File[], incoming: File[]) {
  const files = [...current, ...incoming];
  if (files.length > 10 || files.reduce((total, file) => total + file.size, 0) > 50 * 1024 * 1024) return;
  for (const file of incoming) {
    if (snapshots.has(file)) continue;
    const snapshot = Promise.resolve().then(async () => {
      const bytes = await file.arrayBuffer();
      if (!bytes.byteLength || bytes.byteLength !== file.size) return null;
      return new File([bytes], file.name, {type: file.type, lastModified: file.lastModified});
    }).catch(() => null);
    snapshots.set(file, snapshot);
  }
}

export async function stableAttachment(file: File): Promise<File> {
  const snapshot = snapshots.get(file);
  if (!snapshot) return file;
  const stable = await snapshot;
  if (stable) return stable;
  throw Error(unreadableAttachment(file));
}

export function unreadableAttachment(file: File) {
  return `读不到「${file.name}」。请移除这一份附件，重新从本机选择或从试卷库添加，然后发送。`;
}
