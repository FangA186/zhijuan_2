import { useState } from 'react';
import { ImageIcon, ZoomIn } from 'lucide-react';
import type { WorkbenchFile, WorkbenchSnapshot } from '../../types/conversation';
import { api } from '../../lib/api';
import { previewSource } from './conversationFileSelection';
import { FilePreviewModal } from './FilePreviewModal';

interface Props {
  images: WorkbenchFile[];
  snapshot: WorkbenchSnapshot | null;
}

export function ConversationImageGallery({ images, snapshot }: Props) {
  const [selectedFile, setSelectedFile] = useState<WorkbenchFile | null>(null);
  const [loadedMap, setLoadedMap] = useState<Record<string, boolean>>({});

  if (!images.length) return null;

  const isSingle = images.length === 1;

  const getFullUrl = (file: WorkbenchFile) => {
    const raw = file.preview_url || file.download_url || previewSource(file) ||
      (file.id && snapshot?.session_id ? `/v1/workbench/sessions/${snapshot.session_id}/files/${file.id}` : '');
    return raw ? api.resolveTemplateUrl(raw) : '';
  };

  return (
    <div className="anim-fade-in-up my-2">
      <div className={isSingle ? 'inline-block' : 'flex flex-wrap gap-2.5 max-w-lg'}>
        {images.map((file, idx) => {
          const fullUrl = getFullUrl(file);
          const isLoaded = loadedMap[file.id || idx];

          return (
            <button
              key={file.id || idx}
              type="button"
              aria-label={`查看图片 ${file.name}`}
              onClick={() => setSelectedFile({ ...file, preview_url: fullUrl, download_url: fullUrl })}
              className={`group relative block cursor-pointer overflow-hidden rounded-xl border border-zinc-200/90 bg-zinc-100 shadow-2xs transition-all hover:border-zinc-400 hover:shadow-xs focus:outline-none focus:ring-2 focus:ring-zinc-400 ${
                isSingle ? 'h-40 w-40 sm:h-48 sm:w-48' : 'h-24 w-24 sm:h-28 sm:w-28'
              }`}
            >
              {file.kind === 'original' && file.source_purpose && <span className="absolute left-1 top-1 z-10 rounded bg-white/90 px-1 text-[10px] text-zinc-700">
                {file.source_purpose === 'supplementary' ? '补充资料' : '参考卷'}</span>}
              {fullUrl ? (
                <>
                  <img
                    src={fullUrl}
                    alt={file.name}
                    onLoad={() => setLoadedMap(prev => ({ ...prev, [file.id || idx]: true }))}
                    className={`h-full w-full object-cover transition-transform duration-300 group-hover:scale-105 ${
                      isLoaded ? 'opacity-100' : 'opacity-0'
                    }`}
                  />
                  {!isLoaded && (
                    <div className="anim-shimmer absolute inset-0 flex items-center justify-center bg-zinc-200/60">
                      <span className="text-[10px] text-zinc-400">加载中</span>
                    </div>
                  )}
                  <div className="absolute inset-0 flex items-center justify-center bg-black/25 opacity-0 transition-opacity group-hover:opacity-100">
                    <ZoomIn size={18} className="text-white drop-shadow-xs" />
                  </div>
                </>
              ) : (
                <div className="flex h-full w-full items-center justify-center text-zinc-400">
                  <ImageIcon size={20} />
                </div>
              )}
            </button>
          );
        })}
      </div>

      {selectedFile && (
        <FilePreviewModal
          file={selectedFile}
          onClose={() => setSelectedFile(null)}
        />
      )}
    </div>
  );
}
