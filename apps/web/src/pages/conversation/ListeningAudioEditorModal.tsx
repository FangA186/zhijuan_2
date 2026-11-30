import { useEffect, useState } from 'react';
import { Download, LoaderCircle, X } from 'lucide-react';
import { api } from '../../lib/api';
import { WorkbenchSelect } from '../../components/WorkbenchSelect';
import { WorkbenchDialog } from './WorkbenchDialog';
import type { WorkbenchSnapshot } from '../../types/conversation';
import type { DraftPaper } from '../../types/draftPaper';
import {
  buildListeningAudioPayload, initListeningFormState, normalizeRatePercent,
  RATE_FIELDS, RATE_PRESETS, SPEAKER_LABELS, type ListeningFormState, type RateKey,
} from './listeningAudioForm';
import './listeningAudio.css';

const READ_OPTIONS = [1, 2, 3, 4, 5].map(n => ({ value: String(n), label: `读 ${n} 遍` }));

export function ListeningAudioEditorModal({
  open, snapshot, paper, allowDownload, onRefresh, onClose, form: externalForm, setForm: setExternalForm,
}: {
  open: boolean;
  snapshot: WorkbenchSnapshot;
  paper: DraftPaper | null;
  allowDownload: boolean;
  onRefresh: () => Promise<unknown>;
  onClose: () => void;
  form?: ListeningFormState;
  setForm?: React.Dispatch<React.SetStateAction<ListeningFormState>>;
}) {
  const script = paper?.content?.listening;
  const sections = script?.sections || [];
  const [localForm, setLocalForm] = useState<ListeningFormState>(() => initListeningFormState(script, paper?.spec));
  const form = externalForm || localForm;
  const setForm = setExternalForm || setLocalForm;
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState('');

  const state = snapshot.listening_audio;
  const audioFile = snapshot.files.find(f => f.audience === 'teacher_listening' && f.media_type === 'audio/mpeg');
  const generationJobId = paper?.setup?.generation_job_id || '';
  const busy = submitting || Boolean(state?.active);

  useEffect(() => {
    if (!open || !state?.active) return;
    const timer = window.setInterval(() => { void onRefresh(); }, 2500);
    return () => window.clearInterval(timer);
  }, [open, state?.active, onRefresh]);

  if (!open || !script) return null;

  const setPreset = (key: string) => {
    const preset = RATE_PRESETS[key];
    if (!preset) return;
    setForm(prev => ({ ...prev, rateProfile: key, rates: { ...preset.rates } }));
  };

  const setRateVal = (key: RateKey, val: string) => {
    setForm(prev => ({ ...prev, rates: { ...prev.rates, [key]: val } }));
  };

  const blurRateVal = (key: RateKey) => {
    const fallback = (RATE_PRESETS[form.rateProfile] || RATE_PRESETS.slow_clear).rates[key];
    setForm(prev => ({ ...prev, rates: { ...prev.rates, [key]: normalizeRatePercent(prev.rates[key], fallback) } }));
  };

  const updateTurnText = (secKey: string, itemIdx: number, turnIdx: number, text: string) => {
    setForm(prev => {
      const list = (prev.itemsBySection[secKey] || []).map((item, i) => i !== itemIdx ? item : {
        ...item, turns: item.turns.map((t, j) => j === turnIdx ? { ...t, text } : t),
      });
      return { ...prev, itemsBySection: { ...prev.itemsBySection, [secKey]: list } };
    });
  };

  const updateItemReadCount = (secKey: string, itemIdx: number, val: string) => {
    setForm(prev => {
      const list = (prev.itemsBySection[secKey] || []).map((item, i) => i !== itemIdx ? item : {
        ...item, readCount: val ? Number(val) : null,
      });
      return { ...prev, itemsBySection: { ...prev.itemsBySection, [secKey]: list } };
    });
  };

  const submit = async () => {
    if (!generationJobId) { setError('缺少生成任务信息，请刷新页面后重试'); return; }
    setSubmitting(true); setError('');
    try {
      const payload = buildListeningAudioPayload(form, script);
      await api.requestListeningAudio(snapshot.session_id, snapshot.version, generationJobId, payload, crypto.randomUUID());
      await onRefresh();
    } catch (err) {
      setError(err instanceof Error ? err.message : '合成请求失败，请稍后重试');
    } finally { setSubmitting(false); }
  };

  return <WorkbenchDialog title="听力音频参数与预览" close={onClose} className="draft-tool-dialog la-dialog">
    <header className="draft-dialog-heading">
      <h2>{allowDownload ? '听力音频参数与合成' : '听力音频快速预览'}</h2>
      <button type="button" data-dismiss aria-label="关闭听力音频设置"><X size={18} /></button>
    </header>
    <div className="la-body">
      <div className="la-controls-card">
        <div className="la-controls-row">
          <label className="la-field"><span>语速方案</span>
            <WorkbenchSelect ariaLabel="听力语速方案" value={form.rateProfile} disabled={busy}
              options={Object.entries(RATE_PRESETS).map(([k, v]) => ({ value: k, label: v.label }))}
              onChange={setPreset} />
          </label>
          <label className="la-trial-check">
            <input type="checkbox" checked={form.includeTrialDialog} disabled={busy}
              onChange={e => setForm(prev => ({ ...prev, includeTrialDialog: e.target.checked }))} />
            <span>含考前 16 秒试音音乐与 3 轮试听示范对话</span>
          </label>
        </div>
        <div className="la-rates-grid">
          {RATE_FIELDS.map(({ key, label }) => <label key={key} className="la-rate-item">
            <span>{label}语速</span>
            <input aria-label={`${label}语速`} value={form.rates[key]} disabled={busy} maxLength={6}
              onChange={e => setRateVal(key, e.target.value)} onBlur={() => blurRateVal(key)} />
          </label>)}
        </div>
      </div>

      <div className="la-sections">
        {sections.map(section => {
          const secKey = String(section.order);
          const secReads = form.readCounts[secKey] ?? section.read_count ?? 2;
          const items = form.itemsBySection[secKey] || [];
          return <section key={secKey} className="la-section-card" aria-label={`第 ${section.order} 节听力内容`}>
            <div className="la-section-head">
              <strong>{section.title || `第 ${section.order} 节`}</strong>
              <div className="la-section-reads">
                <span>本节读几遍</span>
                <WorkbenchSelect ariaLabel={`第${section.order}节朗读遍数`} compact value={String(secReads)} disabled={busy}
                  options={READ_OPTIONS} onChange={v => setForm(prev => ({ ...prev, readCounts: { ...prev.readCounts, [secKey]: Number(v) } }))} />
              </div>
            </div>
            <label className="la-inst-field">
              <span>本节引导语</span>
              <input aria-label={`第${section.order}节引导语`} value={form.instructions[secKey] ?? ''} disabled={busy}
                onChange={e => setForm(prev => ({ ...prev, instructions: { ...prev.instructions, [secKey]: e.target.value } }))} />
            </label>
            <div className="la-items">
              {items.map((item, iIdx) => <div key={iIdx} className="la-item-box">
                <div className="la-item-head">
                  <span className="la-item-label">{item.label || `第 ${iIdx + 1} 段`}</span>
                  <div className="la-item-reads">
                    <WorkbenchSelect ariaLabel={`${item.label || `第${iIdx + 1}段`}遍数`} compact
                      value={item.readCount ? String(item.readCount) : ''} disabled={busy}
                      options={[{ value: '', label: `随本节（${secReads} 遍）` }, ...READ_OPTIONS]}
                      onChange={v => updateItemReadCount(secKey, iIdx, v)} />
                  </div>
                </div>
                {item.turns.map((turn, tIdx) => <div key={tIdx} className="la-turn-row">
                  <span className="la-speaker-tag">{SPEAKER_LABELS[turn.speaker] || turn.speaker}</span>
                  <textarea rows={turn.text.length > 75 ? 2 : 1} aria-label={`${item.label || `第${iIdx + 1}段`}第${tIdx + 1}句`}
                    disabled={busy} value={turn.text}
                    onChange={e => updateTurnText(secKey, iIdx, tIdx, e.target.value)} />
                </div>)}
              </div>)}
            </div>
          </section>;
        })}
        <details className="la-extra-narration">
          <summary>卷头提示与结束语（可选）</summary>
          <label className="la-inst-field"><span>卷头提示</span>
            <textarea rows={2} aria-label="卷头提示" value={form.opening} disabled={busy}
              onChange={e => setForm(prev => ({ ...prev, opening: e.target.value }))} /></label>
          <label className="la-inst-field"><span>结束语</span>
            <textarea rows={2} aria-label="结束语" value={form.closing} disabled={busy}
              onChange={e => setForm(prev => ({ ...prev, closing: e.target.value }))} /></label>
        </details>
      </div>
    </div>

    {state?.active && <p className="la-status" role="status"><LoaderCircle size={15} className="final-spin" />正在使用 Edge-TTS 合成音频，完成后自动更新…</p>}
    {state?.status === 'FAILED' && <p className="draft-error" role="alert">{state.error || '合成失败，请核对后重试'}</p>}
    {error && <p className="draft-error" role="alert">{error}</p>}

    <footer className="la-footer">
      <div className="la-footer-player">
        {audioFile?.download_url && <>
          <audio controls preload="none" aria-label="听力音频试听" src={api.resolveTemplateUrl(audioFile.download_url)} />
          {allowDownload && <a className="la-download-btn" href={api.resolveTemplateUrl(audioFile.download_url)} download aria-label="下载听力音频">
            <Download size={14} /><span>下载 MP3</span>
          </a>}
        </>}
      </div>
      <div className="la-footer-actions">
        <button type="button" onClick={onClose}>关闭</button>
        <button type="button" className="six-primary" disabled={busy || !generationJobId} onClick={() => void submit()}>
          {busy ? '正在合成…' : audioFile ? '重新合成音频' : allowDownload ? '生成听力音频' : '生成预览音频'}
        </button>
      </div>
    </footer>
  </WorkbenchDialog>;
}
