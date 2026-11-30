import { useEffect, useState } from 'react';
import { Download, LoaderCircle, Music, SlidersHorizontal } from 'lucide-react';
import { api } from '../../lib/api';
import type { WorkbenchSnapshot } from '../../types/conversation';
import type { DraftPaper } from '../../types/draftPaper';
import { ListeningAudioEditorModal } from './ListeningAudioEditorModal';
import {
  buildListeningAudioPayload, formatListeningSummary, initListeningFormState, type ListeningFormState,
} from './listeningAudioForm';
import './listeningAudio.css';

export function ListeningAudioPanel({ snapshot, paper, onRefresh }: {
  snapshot: WorkbenchSnapshot; paper: DraftPaper | null; onRefresh: () => Promise<unknown>;
}) {
  const script = paper?.content?.listening;
  const [form, setForm] = useState<ListeningFormState>(() => initListeningFormState(script, paper?.spec));
  const [editorOpen, setEditorOpen] = useState(false);
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState('');

  const state = snapshot.listening_audio;
  const audioFile = snapshot.files.find(file => file.audience === 'teacher_listening' && file.media_type === 'audio/mpeg');
  const generationJobId = paper?.setup?.generation_job_id || '';
  const busy = submitting || Boolean(state?.active);

  useEffect(() => {
    if (!state?.active) return;
    const timer = window.setInterval(() => { void onRefresh(); }, 2500);
    return () => window.clearInterval(timer);
  }, [state?.active, onRefresh]);

  if (!script) return null;

  const quickGenerate = async () => {
    if (!generationJobId) { setError('缺少生成任务信息，请刷新后重试'); return; }
    setSubmitting(true); setError('');
    try {
      const payload = buildListeningAudioPayload(form, script);
      await api.requestListeningAudio(snapshot.session_id, snapshot.version, generationJobId, payload, crypto.randomUUID());
      await onRefresh();
    } catch (err) {
      setError(err instanceof Error ? err.message : '合成请求失败，请稍后重试');
    } finally { setSubmitting(false); }
  };

  return <section className="la-card" aria-label="听力音频">
    <div className="la-card-head">
      <div className="la-card-title">
        <Music size={18} aria-hidden="true" />
        <div>
          <h3>听力音频（MP3）</h3>
          <p className="la-card-summary">{formatListeningSummary(form)}</p>
        </div>
      </div>
      <div className="la-card-actions">
        <button type="button" className="la-secondary-btn" disabled={busy} onClick={() => setEditorOpen(true)}>
          <SlidersHorizontal size={14} aria-hidden="true" /><span>调整参数与文本</span>
        </button>
        <button type="button" className="final-primary" disabled={busy || !generationJobId} onClick={() => void quickGenerate()}>
          {busy ? '正在合成…' : audioFile ? '重新合成' : '生成听力音频'}
        </button>
      </div>
    </div>
    {state?.active && <p className="la-status" role="status"><LoaderCircle size={15} className="final-spin" />正在合成听力音频，完成后自动更新…</p>}
    {state?.status === 'FAILED' && <p className="draft-error" role="alert">{state.error || '合成失败，请核对后重试'}</p>}
    {error && <p className="draft-error" role="alert">{error}</p>}
    {audioFile?.download_url && <div className="la-player-bar">
      <audio controls preload="none" aria-label="听力音频试听" src={api.resolveTemplateUrl(audioFile.download_url)} />
      <a className="la-download-btn" href={api.resolveTemplateUrl(audioFile.download_url)} download aria-label="下载听力音频">
        <Download size={14} aria-hidden="true" /><span>下载 MP3</span>
      </a>
    </div>}
    <ListeningAudioEditorModal open={editorOpen} snapshot={snapshot} paper={paper} allowDownload
      onRefresh={onRefresh} onClose={() => setEditorOpen(false)} form={form} setForm={setForm} />
  </section>;
}
