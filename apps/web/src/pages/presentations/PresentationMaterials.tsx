import { useEffect, useRef, useState } from 'react';
import { clipboardAttachments } from '../conversation/clipboardAttachments';
import { FileText, Paperclip, X } from 'lucide-react';
import { uploadPresentationMaterial } from '../../lib/apiPresentations';
import type { PresentationMaterial, PresentationMaterialRole } from '../../types/presentation';

const formats = '.ppt,.pptx,.doc,.docx,.pdf,.txt';
const storageKey = 'zhijuan_presentation_materials_v1';
const maxBytes = 50 * 1024 * 1024;
const busyNotice = '正在读取附件，请稍后再添加。';

type Row = {
  key: string;
  name: string;
  size: number;
  role: PresentationMaterialRole;
  material?: PresentationMaterial;
  error?: string;
};

function restore(): Row[] {
  try {
    const rows = JSON.parse(sessionStorage.getItem(storageKey) || '[]');
    return Array.isArray(rows) ? rows.filter(r => r?.material?.id && typeof r.name === 'string' &&
      ['reference', 'requirements', 'template'].includes(r.role)).slice(0, 10) : [];
  } catch { return []; }
}

export function usePresentationMaterials() {
  const [rows, setRows] = useState<Row[]>(restore);
  const [busy, setBusy] = useState(false);
  const [notice, setNotice] = useState('');
  const active = useRef<AbortController | null>(null);
  useEffect(() => () => active.current?.abort(), []);
  useEffect(() => {
    try {
      const ready = rows.filter(r => r.material);
      if (ready.length) sessionStorage.setItem(storageKey, JSON.stringify(ready));
      else sessionStorage.removeItem(storageKey);
    } catch { /* The in-memory selection remains usable in private mode. */ }
  }, [rows]);

  async function add(files: File[]) {
    if (!files.length) return;
    if (active.current) { setNotice(busyNotice); return; }
    if (files.some(file => !formats.split(',').some(ext => file.name.toLowerCase().endsWith(ext)))) {
      setNotice('支持 PPT、PPTX、DOC、DOCX、PDF 或 TXT，本次文件未添加。'); return;
    }
    const total = rows.reduce((sum, r) => sum + r.size, 0) + files.reduce((sum, f) => sum + f.size, 0);
    if (rows.length + files.length > 10 || total > maxBytes) {
      setNotice('最多 10 个附件，合计不超过 50 MB。'); return;
    }
    setNotice('');
    const batch = files.map(file => ({ key: crypto.randomUUID(), name: file.name, size: file.size, role: 'reference' as const }));
    const controller = new AbortController();
    active.current = controller;
    setBusy(true);
    setRows(old => [...old, ...batch]);
    for (const [i, file] of files.entries()) {
      if (controller.signal.aborted) break;
      let change: Partial<Row>;
      try {
        const material = await uploadPresentationMaterial(file, { signal: controller.signal });
        change = { material };
      } catch (err) {
        if (controller.signal.aborted) break;
        change = { error: err instanceof Error ? err.message : '读取失败，请移除后重新选择' };
      }
      setRows(old => old.map(r => r.key === batch[i].key ? { ...r, ...change } : r));
    }
    if (!controller.signal.aborted) {
      setBusy(false);
      setNotice(current => current === busyNotice ? '' : current);
    }
    active.current = null;
  }

  return {
    rows, busy, notice, add, setNotice,
    blocked: busy || rows.some(r => !r.material),
    references: rows.flatMap(r => r.material ? [{ id: r.material.id, role: r.role }] : []),
    remove: (id: string) => { setNotice(''); setRows(old => old.filter(r => r.key !== id)); },
    choose: (id: string, role: PresentationMaterialRole) => setRows(old => old.map(r => r.key === id ? { ...r, role } : r)),
  };
}

export type PresentationMaterialsState = ReturnType<typeof usePresentationMaterials>;

export function usePresentationFilePaste(state: PresentationMaterialsState, disabled: boolean) {
  const { add, setNotice } = state;
  useEffect(() => {
    function onPaste(event: ClipboardEvent) {
      if (event.defaultPrevented || !event.clipboardData) return;
      const { files, nativeFile } = clipboardAttachments(event.clipboardData);
      if (!nativeFile) return;
      event.preventDefault();
      if (disabled) return;
      if (!files.length) {
        setNotice('浏览器未提供文件，请复制文件本身，或点击「添加文件」。');
        return;
      }
      void add(files);
    }
    document.addEventListener('paste', onPaste);
    return () => document.removeEventListener('paste', onPaste);
  }, [add, disabled, setNotice]);
}

export function PresentationAttachButton({ state, disabled }: {
  state: PresentationMaterialsState;
  disabled: boolean;
}) {
  const picker = useRef<HTMLInputElement>(null);
  return (
    <>
      <button
        type="button"
        className="ppt-tool-pill"
        title="添加附件（支持 PPT、Word、PDF、TXT，也可直接粘贴）"
        onClick={() => picker.current?.click()}
        disabled={disabled || state.busy}
      >
        <Paperclip size={15} aria-hidden="true" />
        <span>添加文件</span>
        {state.rows.length > 0 && <em className="ppt-pill-count">{state.rows.length}</em>}
      </button>
      <input
        ref={picker}
        type="file"
        hidden
        multiple
        accept={formats}
        aria-label="上传参考文件"
        onChange={e => {
          const selected = Array.from(e.currentTarget.files || []);
          e.currentTarget.value = '';
          void state.add(selected);
        }}
      />
    </>
  );
}

export function PresentationMaterialChips({ state, disabled }: {
  state: PresentationMaterialsState;
  disabled: boolean;
}) {
  usePresentationFilePaste(state, disabled);
  if (!state.notice && state.rows.length === 0) return null;
  const template = state.rows.find(r => r.role === 'template');
  return (
    <div className="ppt-files-strip">
      {state.notice && <p role="alert" className="ppt-field-error">{state.notice}</p>}
      {state.rows.length > 0 && (
        <ul className="ppt-files-list" aria-label="已添加的参考文件">
          {state.rows.map(r => (
            <li key={r.key} className="ppt-file-chip">
              <FileText size={14} className="ppt-file-icon" aria-hidden="true" />
              <span className="ppt-file-name" title={r.name}>{r.name}</span>
              {r.error ? (
                <span role="alert" className="ppt-field-error">{r.error}</span>
              ) : !r.material ? (
                <span role="status" className="ppt-file-reading">正在读取…</span>
              ) : (
                <select
                  aria-label={r.name + '用途'}
                  value={r.role}
                  disabled={disabled}
                  onChange={e => state.choose(r.key, e.target.value as PresentationMaterialRole)}
                >
                  <option value="reference">参考内容</option>
                  <option value="requirements">命题与排版要求</option>
                  {r.material.format === 'pptx' && (
                    <option value="template" disabled={Boolean(template && template.key !== r.key)}>
                      版式模板
                    </option>
                  )}
                </select>
              )}
              <button
                type="button"
                className="ppt-file-remove"
                disabled={disabled || (!r.material && !r.error)}
                aria-label={'移除 ' + r.name}
                onClick={() => state.remove(r.key)}
              >
                <X size={14} aria-hidden="true" />
              </button>
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}
