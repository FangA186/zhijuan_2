import { ReferenceSourceCard } from './ReferenceSourceCard';
import { SelectedTextbookCard } from './SelectedTextbookCard';
import { useState, type ChangeEvent, type CSSProperties, type RefObject } from 'react';
import { BookOpen, X, ChevronRight } from 'lucide-react';
import type { WorkbenchFile } from '../../types/conversation';
import type { useConversation } from './useConversation';
import { MultiTextbookSelector } from './MultiTextbookSelector';
import { FilePreviewModal } from './FilePreviewModal';
import { LibraryDialog } from './ReferenceLibraryPicker';
import { WorkbenchDialog } from './WorkbenchDialog';
import { stageAttachmentBytes } from './pendingAttachmentBytes';
import './preparationMaterials.css';

type State = ReturnType<typeof useConversation>;

function pendingToFile(file: File): WorkbenchFile {
  const isPdf = /\.pdf$/i.test(file.name) || file.type === 'application/pdf';
  const isDocx = /\.docx?$/i.test(file.name) || file.type.includes('wordprocessingml');
  const isImage = /\.(png|jpe?g|webp)$/i.test(file.name) || file.type.startsWith('image/');
  const mediaType = file.type || (isPdf ? 'application/pdf' : isDocx ? 'application/vnd.openxmlformats-officedocument.wordprocessingml.document' : isImage ? 'image/png' : 'application/octet-stream');
  const blobUrl = URL.createObjectURL(file);
  return { id: 'pending-' + file.name, kind: 'original', name: file.name, version: null, status: 'READY',
    media_type: mediaType, preview_url: blobUrl, download_url: blobUrl };
}

export function DraftRequirementSources({ state, bookButton, unitHint }: {
  state: State; bookButton: RefObject<HTMLButtonElement | null>; unitHint?: string;
}) {
  const snapshot = state.snapshot!;
  const [booksOpen, setBooksOpen] = useState(false);
  const [previewFile, setPreviewFile] = useState<WorkbenchFile | null>(null);
  const [libraryOpen, setLibraryOpen] = useState(false);

  const books = snapshot.curriculum_selection?.textbooks || [];
  const originals = snapshot.files.filter(f => f.kind === 'original');
  const template = [...originals].reverse().find(f => f.source_purpose !== 'supplementary'
    && (!snapshot.structure || f.template_id === snapshot.structure.template_id));
  const pending = state.files.find(f => state.uploadPurposeForFile(f) === 'template');
  const activeName = pending?.name || template?.name;
  const canUpload = state.role === 'teacher' && !state.busy && state.snapshot?.capabilities.can_upload;

  const handlePreview = () => {
    if (pending) setPreviewFile(pendingToFile(pending));
    else if (template) setPreviewFile(template);
  };
  const removePending = () => {
    if (pending) state.setFiles(prev => prev.filter(f => f !== pending));
  };
  const onFileChange = (event: ChangeEvent<HTMLInputElement>) => {
    if (!canUpload) return;
    const files = Array.from(event.target.files || []);
    if (!files.length) return;
    stageAttachmentBytes(state.files, files);
    files.forEach(state.markLibraryTemplate);
    state.setFiles(previous => [...previous.filter(f => state.uploadPurposeForFile(f) !== 'template'), ...files]);
    event.target.value = '';
  };

  return <div className="wb-materials">
    <div className="wb-material-grid">
      {books.length ? <SelectedTextbookCard books={books} bookButton={bookButton} onChoose={() => setBooksOpen(true)} unitHint={unitHint}/> :
      <section className="wb-material-card wb-textbook-empty" aria-label="教材">
        <div className="wb-material-card-heading"><BookOpen size={21} strokeWidth={1.5} aria-hidden="true" />
          <span>教材</span>
          <ChevronRight className="wb-card-arrow" size={17} aria-hidden="true" /></div>
        <div className="wb-textbook-stack">
          <button ref={bookButton} type="button" className="wb-stack-control" aria-label="选择教材"
            title="选择教材与范围" onClick={() => setBooksOpen(true)}>
            <span className="wb-cover-stage">
              <span className="wb-stacked-cover" style={{'--cover-depth': 1, zIndex: 1} as CSSProperties} aria-hidden="true" />
              <span className="wb-stacked-cover" style={{'--cover-depth': 0, zIndex: 2} as CSSProperties}>
                <span className="wb-cover-fallback"><BookOpen size={26} strokeWidth={1.4} /><span>教材库</span>
                  <span>选择教材</span></span>
              </span>
            </span>
          </button>
        </div>
        <div className="wb-material-value"><strong>选择教材与范围</strong><small>点击封面挑选教材</small></div>
      </section>}
      <ReferenceSourceCard name={activeName} pending={pending} canUpload={!!canUpload}
        onLibrary={() => setLibraryOpen(true)} onFileChange={onFileChange} onPreview={handlePreview} onRemove={removePending}/>

    </div>
    {booksOpen && <WorkbenchDialog title="教材与范围" close={() => setBooksOpen(false)}>
      <header className="draft-dialog-heading"><h2>教材与范围</h2><button data-dismiss aria-label="关闭教材与范围"><X size={18}/></button></header>
      <fieldset disabled={state.role !== 'teacher'}><MultiTextbookSelector selection={snapshot.curriculum_selection}
        busy={state.busy} error={state.error} onSave={state.saveCurriculumSelection}/></fieldset>
    </WorkbenchDialog>}
    {libraryOpen && <LibraryDialog state={state} close={() => setLibraryOpen(false)}/>}
    {previewFile && <FilePreviewModal file={previewFile} onClose={() => setPreviewFile(null)}/>}
  </div>;
}
