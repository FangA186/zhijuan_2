import { useState } from 'react';
import { Download, Eye, FileText, ImageIcon, ZoomIn } from 'lucide-react';
import type { WorkbenchFile, WorkbenchSnapshot } from '../../types/conversation';
import { api } from '../../lib/api';
import { previewSource } from './conversationFileSelection';
import { attachmentStatus } from './attachmentStatus';
import { FilePreviewModal } from './FilePreviewModal';

interface Props {
  file: WorkbenchFile;
  snapshot: WorkbenchSnapshot | null;
}

const kindLabels = { original: '原卷参考', blank: '空白模板卷', generated: '成卷交付物', layout_preview: '版式预览候选' };

export function ConversationFileCapsule({ file, snapshot }: Props) {
  const [modalOpen, setModalOpen] = useState(false);
  const [imgLoaded, setImgLoaded] = useState(false);
  const isImage = file.media_type?.startsWith('image/') || /\.(png|jpe?g|webp|gif)$/i.test(file.name);
  const kindLabel = file.kind === 'original' && file.source_purpose === 'supplementary' ? '补充资料' : kindLabels[file.kind];
  const isReady = file.status === 'READY';
  const structure = snapshot?.structure;
  const historicalUnverified = file.kind === 'generated' &&
    !snapshot?.reference_layout?.render_files?.some(rendered => rendered.asset_id === file.id);
  const source = previewSource(file);
  const rawUrl = file.preview_url || file.download_url || source ||
    (file.id && snapshot?.session_id ? `/v1/workbench/sessions/${snapshot.session_id}/files/${file.id}` : '');
  const fullUrl = rawUrl ? api.resolveTemplateUrl(rawUrl) : '';

  if (isImage) {
    return (
      <div className="anim-fade-in-up my-1.5 inline-block">
        <div className="flex items-center gap-3 rounded-xl border border-zinc-200/90 bg-white p-2 shadow-2xs transition-all hover:border-zinc-400">
          <button
            type="button"
            aria-label={`查看图片 ${file.name}`}
            onClick={() => setModalOpen(true)}
            className="group relative flex h-16 w-16 shrink-0 cursor-pointer items-center justify-center overflow-hidden rounded-lg border border-zinc-200 bg-zinc-100"
          >
            {fullUrl ? (
              <>
                <img
                  src={fullUrl}
                  alt={file.name}
                  onLoad={() => setImgLoaded(true)}
                  className={`h-full w-full object-cover transition-all duration-300 group-hover:scale-105 ${imgLoaded ? 'opacity-100' : 'opacity-0'}`}
                />
                {!imgLoaded && (
                  <div className="anim-shimmer absolute inset-0 flex items-center justify-center bg-zinc-200/60">
                    <span className="text-[10px] text-zinc-400">加载中</span>
                  </div>
                )}
                <div className="absolute inset-0 flex items-center justify-center bg-black/30 opacity-0 transition-opacity group-hover:opacity-100">
                  <ZoomIn size={16} className="text-white drop-shadow-xs" />
                </div>
              </>
            ) : (
              <div className="anim-shimmer flex h-full w-full items-center justify-center bg-zinc-100 text-zinc-400">
                <ImageIcon size={18} />
              </div>
            )}
          </button>
          <div className="min-w-0 pr-2 text-xs">
            <div className="flex items-center gap-1.5">
              <span className="max-w-[150px] sm:max-w-[200px] truncate font-medium text-zinc-900" title={file.name}>{file.name}</span>
              <span className="shrink-0 rounded bg-zinc-100 px-1.5 py-0.5 text-[10px] text-zinc-600">{kindLabel}</span>
            </div>
            <p className="mt-0.5 text-[11px] text-zinc-500">{attachmentStatus(file, snapshot)} · 点击缩略图查看大图</p>
            <div className="mt-1 flex items-center gap-2 text-[11px]">
              <button type="button" onClick={() => setModalOpen(true)} className="flex items-center gap-0.5 text-zinc-700 hover:text-black">
                <Eye size={11} /><span>预览</span>
              </button>
              {fullUrl && (
                <a href={fullUrl} download={file.name} className="flex items-center gap-0.5 text-zinc-700 hover:text-black">
                  <Download size={11} /><span>下载</span>
                </a>
              )}
            </div>
          </div>
        </div>
        {modalOpen && isReady && <FilePreviewModal file={{ ...file, preview_url: fullUrl, download_url: fullUrl }} onClose={() => setModalOpen(false)} />}
      </div>
    );
  }

  return (
    <div className="anim-fade-in-up my-1.5 max-w-lg">
      <div className="flex flex-col items-stretch gap-3 rounded-xl border border-zinc-200 bg-white p-3 shadow-2xs transition-all hover:border-zinc-300 sm:flex-row sm:items-center sm:justify-between">
        <div className="flex min-w-0 flex-1 items-center gap-3">
          <div className="flex h-10 w-10 shrink-0 items-center justify-center rounded-lg border border-zinc-200 bg-zinc-50 text-zinc-800">
            <FileText size={20} />
          </div>
          <div className="min-w-0">
            <div className="flex flex-wrap items-center gap-2">
              <h4 className="max-w-full break-all text-xs font-semibold text-zinc-900 sm:max-w-[240px] sm:truncate" title={file.name}>{file.name}</h4>
              <span className="shrink-0 rounded bg-zinc-100 px-1.5 py-0.5 text-[10px] font-medium text-zinc-600">{kindLabel}</span>
            </div>
            <p className="mt-0.5 text-[11px] text-zinc-500">
              {file.current_native_draft ? '学生卷草稿，版式及题目待复核'
                : file.audience === 'teacher_listening' && file.status === 'READY' ? '教师听力材料，请与学生卷配套核对'
                : historicalUnverified ? '历史排版，尚未通过本次参考版式核对；保留为历史文件'
                : file.kind === 'layout_preview' ? '仅供教师对照，未锁定版式，不是成卷文件'
                : file.kind === 'blank' && structure
                ? `已提取 ${structure.sections.length} 大题 · 版式 ${structure.layout?.paper_size || 'A4'}`
                : attachmentStatus(file, snapshot)}
            </p>
          </div>
        </div>
        <div className="flex shrink-0 items-center justify-end gap-1.5 sm:ml-3">
          {isReady && (
            <button
              type="button"
              onClick={() => setModalOpen(true)}
              className="flex items-center gap-1 rounded-lg border border-zinc-200 bg-zinc-50 px-2.5 py-1 text-xs font-medium text-zinc-700 hover:bg-zinc-100"
            >
              <Eye size={12} /><span>预览</span>
            </button>
          )}
          {isReady && file.download_url && (
            <a
              href={api.resolveTemplateUrl(file.download_url)}
              download={file.name}
              className="flex items-center gap-1 rounded-lg border border-zinc-200 bg-zinc-50 px-2.5 py-1 text-xs font-medium text-zinc-700 hover:bg-zinc-100"
            >
              <Download size={12} /><span>下载</span>
            </a>
          )}
        </div>
      </div>
      {modalOpen && isReady && <FilePreviewModal file={file} onClose={() => setModalOpen(false)} />}
    </div>
  );
}
