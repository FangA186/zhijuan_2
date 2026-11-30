// Clipboard files and items are alternate representations of the same payload.
export function clipboardAttachments(data: DataTransfer) {
  const listed = Array.from(data.files || []);
  const items = Array.from(data.items || []);
  const files = listed.length ? listed : items.filter(item => item.kind === 'file')
    .map(item => item.getAsFile()).filter((file): file is File => Boolean(file));
  const nativeFile = files.length > 0 || Array.from(data.types || []).includes('Files')
    || items.some(item => item.kind === 'file')
    || /^file:\/\//i.test(data.getData('text/uri-list') || '');
  return { nativeFile, files: files.map((file, index) => {
    const extension = { 'image/png': 'png', 'image/jpeg': 'jpg' }[file.type];
    if (extension && !/\.[^./\\]+$/.test(file.name)) {
      return new File([file], `粘贴图片-${Date.now()}-${index + 1}.${extension}`, {
        type: file.type, lastModified: file.lastModified,
      });
    }
    return file;
  }) };
}

export function pastedAttachmentError(current: File[], incoming: File[]) {
  if (current.length + incoming.length > 10) return '附件最多10个，请先移除部分附件再粘贴。';
  if (incoming.some(file => !/\.(pdf|docx?|png|jpe?g)$/i.test(file.name))) {
    return '附件仅支持 PDF、DOC、DOCX、PNG、JPEG，未添加本次粘贴的文件。';
  }
  if (incoming.some(file => file.size > 50 * 1024 * 1024)) return '单个附件不能超过50 MB，未添加本次粘贴的文件。';
  if ([...current, ...incoming].reduce((total, file) => total + file.size, 0) > 50 * 1024 * 1024) return '单次附件总大小不能超过50 MB，未添加本次粘贴的文件。';
  if (incoming.some(file => file.size === 0)) return '剪贴板中的文件为空或尚未下载，请下载完成后重新复制。';
  return '';
}
