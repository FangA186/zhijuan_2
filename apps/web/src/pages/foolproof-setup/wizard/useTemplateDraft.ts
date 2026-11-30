import { useCallback, useEffect, useRef, useState } from 'react';
import { api } from '../../../lib/api';
import type { TemplateDocument } from '../../../types/templateDocument';
import type { TemplateAssetDetail } from '../../../types/templateDocument';
import { useTemplateHistory } from './useTemplateHistory';

export function useTemplateDraft(templateId: string) {
  const history = useTemplateHistory();
  const documentRef = useRef(history.document); documentRef.current = history.document;
  const [etag, setEtag] = useState(''); const etagRef = useRef('');
  const [draftVersion, setDraftVersion] = useState(0); const versionRef = useRef(0);
  const [assetUrls, setAssetUrls] = useState<Record<string, string>>({}); const [assetDetails, setAssetDetails] = useState<Record<string, TemplateAssetDetail>>({});
  const [loading, setLoading] = useState(true); const [saving, setSaving] = useState(false);
  const [conflict, setConflict] = useState(false); const [error, setError] = useState(''); const [saved, setSaved] = useState(true);
  const [restoreAvailable, setRestoreAvailable] = useState(false); const saveRef = useRef(false); const localDirty = useRef(false);
  const backupKey = `zhijuan_template_document_backup:${templateId}`;
  const load = useCallback(async () => {
    setLoading(true); setError('');
    try {
      const result = await api.getTemplateDraft(templateId);
      etagRef.current = result.etag; setEtag(result.etag); versionRef.current = result.draft_version; setDraftVersion(result.draft_version);
      setAssetUrls(result.asset_urls); setAssetDetails(result.asset_details);
      history.replace(result.document); documentRef.current = result.document; localDirty.current = false; setSaved(true);
      const backup = localStorage.getItem(backupKey);
      setRestoreAvailable(Boolean(backup && backup !== JSON.stringify(result.document)));
    } catch (cause) { setError(cause instanceof Error ? cause.message : '草稿读取失败'); }
    finally { setLoading(false); }
  }, [backupKey, history.replace, templateId]);
  useEffect(() => { void load(); }, [load]);

  const change = (document: TemplateDocument) => {
    history.change(document); localDirty.current = true; setSaved(false);
  };
  useEffect(() => { if (localDirty.current && history.document) localStorage.setItem(backupKey, JSON.stringify(history.document)); }, [backupKey, history.document]);
  const restore = () => {
    try { const backup = localStorage.getItem(backupKey); if (backup) { const doc = JSON.parse(backup) as TemplateDocument; history.replace(doc); documentRef.current = doc; localDirty.current = true; setSaved(false); } }
    catch { setError('本地副本无法读取，服务器草稿仍可使用。'); }
    setRestoreAvailable(false);
  };
  const save = useCallback(async (): Promise<{ draftVersion: number; etag: string } | null> => {
    const document = history.document;
    if (!document || !etagRef.current || conflict || saveRef.current) return null;
    if (!localDirty.current) return { draftVersion: versionRef.current, etag: etagRef.current };
    saveRef.current = true; setSaving(true); setError('');
    try {
      const result = await api.saveTemplateDraft(templateId, document, etagRef.current, versionRef.current);
      etagRef.current = result.etag; setEtag(result.etag); versionRef.current = result.draft_version; setDraftVersion(result.draft_version);
      const latest = documentRef.current;
      if (JSON.stringify(latest) === JSON.stringify(document)) { setSaved(true); localDirty.current = false; localStorage.removeItem(backupKey); }
      else setSaved(false);
      return { draftVersion: result.draft_version, etag: result.etag };
    } catch (cause) {
      const status = typeof cause === 'object' && cause !== null && 'status' in cause ? Number(cause.status) : 0;
      if (status === 409 || status === 412) setConflict(true);
      setError(cause instanceof Error ? cause.message : '草稿保存失败');
      return null;
    } finally { saveRef.current = false; setSaving(false); }
  }, [backupKey, conflict, history.document, templateId]);
  const undo = () => { if (history.canUndo) { history.undo(); localDirty.current = true; setSaved(false); } };
  const redo = () => { if (history.canRedo) { history.redo(); localDirty.current = true; setSaved(false); } };
  return { ...history, etag, draftVersion, assetUrls, assetDetails, loading, saving, saved, conflict, error, setError, load, save, change, undo, redo, restore, restoreAvailable, setConflict };
}
