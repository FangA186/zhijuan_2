import { useEffect, useState } from 'react';
import { WorkbenchDialog } from './WorkbenchDialog';
import { Download, FileText, RefreshCw, X } from 'lucide-react';
import type { WorkbenchFile } from '../../types/conversation';
import { api } from '../../lib/api';
import { previewSource } from './conversationFileSelection';
import { FilePreviewImageToolbar } from './FilePreviewToolbar';

interface Props {
  file: WorkbenchFile;
  onClose: () => void;
}

const kindLabels = { original: '原卷参考', blank: '空白模板', generated: '生成试卷', layout_preview: '未锁版式预览候选' };

export function FilePreviewModal({ file, onClose }: Props) {
  const [blobUrl, setBlobUrl] = useState('');
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  const [zoom, setZoom] = useState(1);
  const [rotation, setRotation] = useState(0);

  const isImage = file.media_type?.startsWith('image/') || /\.(png|jpe?g|webp|gif)$/i.test(file.name);
  const isPdf = file.media_type === 'application/pdf' || /\.pdf$/i.test(file.name);
  const isDocx = file.media_type?.includes('wordprocessingml') || /\.docx?$/i.test(file.name);

  const preview = previewSource(file) || file.preview_url || (isPdf ? file.download_url : '');
  const resolvedPreviewUrl = preview ? api.resolveTemplateUrl(preview) : '';
  const downloadSource = file.download_url || file.preview_url || previewSource(file) || '';
  const resolvedDownloadUrl = downloadSource ? api.resolveTemplateUrl(downloadSource) : '';

  useEffect(() => {
    if (isImage || !resolvedPreviewUrl) {
      setLoading(false);
      return;
    }
    const controller = new AbortController();
    let url = '';
    setLoading(true);
    setError('');
    void (async () => {
      try {
        const res = await fetch(resolvedPreviewUrl, { signal: controller.signal });
        if (!res.ok) throw new Error(`读取文件失败 (${res.status})`);
        let blob = await res.blob();
        if (controller.signal.aborted) return;
        if (!blob.type.includes('pdf') && !blob.type.startsWith('image/')) {
          const header = await blob.slice(0, 5).text();
          if (!header.startsWith('%PDF-')) throw new Error('当前文档暂无 PDF 预览，请直接下载后查看');
          blob = new Blob([blob], {type: 'application/pdf'});
        }
        url = URL.createObjectURL(blob);
        setBlobUrl(url);
      } catch (err) {
        if (!controller.signal.aborted) setError(err instanceof Error ? err.message : '加载失败');
      } finally {
        if (!controller.signal.aborted) setLoading(false);
      }
    })();
    return () => { controller.abort(); if (url) URL.revokeObjectURL(url); };
  }, [isImage, resolvedPreviewUrl]);

  return <WorkbenchDialog title={`预览文件：${file.name}`} close={onClose}
    className="wb-file-preview h-dvh w-dvw max-w-none max-h-none flex flex-col bg-zinc-950 text-white select-none">
      <header className="flex shrink-0 items-center justify-between border-b border-zinc-800/80 bg-zinc-950/80 px-4 py-3 backdrop-blur-md">
        <div className="flex min-w-0 items-center gap-2 pr-3">
          <h2 className="max-w-[200px] sm:max-w-md truncate text-xs sm:text-sm font-semibold text-zinc-100" title={file.name}>
            {file.name}
          </h2>
          <span className="shrink-0 rounded bg-zinc-800 px-2 py-0.5 text-[10px] text-zinc-400">
            {file.source_purpose === 'supplementary' ? '补充资料' : kindLabels[file.kind] || '参考原件'}
          </span>
        </div>
        <div className="flex items-center gap-1.5 sm:gap-2">
          {isImage && <FilePreviewImageToolbar zoom={zoom} setZoom={setZoom} setRotation={setRotation} />}
          {resolvedDownloadUrl && (
            <a
              href={resolvedDownloadUrl}
              download={file.name}
              aria-label={isImage ? '下载原图' : '下载原文件'}
              className="flex items-center gap-1 rounded-lg border border-zinc-700 bg-zinc-800/90 px-3 py-1.5 text-xs font-medium text-zinc-200 hover:bg-zinc-700 hover:text-white"
            >
              <Download size={13} />
              <span className="hidden sm:inline">{isImage ? '下载原图' : '下载原文件'}</span>
            </a>
          )}
          <button
            autoFocus
            type="button"
            aria-label="关闭预览"
            data-dismiss
            className="rounded-lg p-1.5 text-zinc-400 hover:bg-zinc-800 hover:text-white"
          >
            <X size={20} />
          </button>
        </div>
      </header>

      <div data-dismiss-self
        className="relative flex flex-1 min-h-0 items-center justify-center overflow-auto p-4 sm:p-8"
      >
        {isImage ? (
          resolvedPreviewUrl || resolvedDownloadUrl ? (
            <img
              src={resolvedPreviewUrl || resolvedDownloadUrl}
              alt={file.name}
              style={{
                transform: `scale(${zoom}) rotate(${rotation}deg)`,
                transformOrigin: 'center center',
                transition: 'transform 0.15s ease-out',
              }}
              className="max-h-[82vh] max-w-[88vw] rounded-md object-contain shadow-2xl"
              onError={() => setError('图片加载失败，请尝试直接下载查看')}
            />
          ) : (
            <p className="text-xs text-zinc-400">未能获取图片预览地址</p>
          )
        ) : loading ? (
          <div className="flex items-center gap-2 text-xs text-zinc-400">
            <RefreshCw size={14} className="animate-spin" />
            <span>正在加载文档...</span>
          </div>
        ) : error ? (
          <div className="text-center p-4">
            <p className="text-xs text-rose-400">{error}</p>
            {resolvedDownloadUrl && (
              <a href={resolvedDownloadUrl} download={file.name} className="mt-2 inline-block text-xs text-zinc-300 underline">
                点击直接下载文档
              </a>
            )}
          </div>
        ) : blobUrl ? (
          <iframe
            title={`PDF预览：${file.name}`}
            src={`/vendor/pdfjs/web/viewer.html?file=${encodeURIComponent(blobUrl)}`}
            className="h-full w-full max-w-5xl rounded-xl border border-zinc-800 bg-white shadow-2xl"
          />
        ) : isDocx ? (
          <div className="flex max-w-sm flex-col items-center rounded-2xl border border-zinc-800 bg-zinc-900/90 p-8 text-center shadow-2xl">
            <div className="mb-4 flex h-14 w-14 items-center justify-center rounded-2xl border border-zinc-700 bg-zinc-800 text-zinc-200">
              <FileText size={28} />
            </div>
            <h3 className="mb-1 text-xs font-semibold text-zinc-100">{file.name}</h3>
            <span className="mb-3 rounded bg-zinc-800 px-2 py-0.5 text-[10px] text-zinc-400">Word 文档 (.docx)</span>
            <p className="mb-5 text-[11px] leading-relaxed text-zinc-400">Word 文档暂不支持直接内嵌渲染，请下载后在本地打开查看。</p>
            {resolvedDownloadUrl && (
              <a href={resolvedDownloadUrl} download={file.name} className="flex items-center gap-1.5 rounded-lg bg-zinc-100 px-4 py-2 text-xs font-medium text-zinc-900 hover:bg-white">
                <Download size={14} /><span>下载 Word 文档</span>
              </a>
            )}
          </div>
        ) : (
          <p className="text-xs text-zinc-400">该文件暂不支持内嵌预览，请使用下载功能</p>
        )}
      </div>
    </WorkbenchDialog>;
}
