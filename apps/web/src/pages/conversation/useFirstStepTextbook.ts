import { useEffect, useRef, useState } from 'react';
import { api } from '../../lib/api';
import type { TextbookSummary } from '../../types/spec';

/** A per-session local draft; server confirmation remains the authority. */
export function useFirstStepTextbook(sessionId?: string, initial?: TextbookSummary | null) {
  const [selection, setSelection] = useState<{session?: string; material: TextbookSummary | null}>({material:null});
  const [query, setQuery] = useState('');
  const [error, setError] = useState('');
  const request = useRef(0);
  useEffect(() => {
    const ticket = ++request.current;
    setQuery(''); setError('');
    if (!sessionId) return;
    let saved: string | null = null;
    try {
      const raw = localStorage.getItem(`zhijuan:textbook-draft:${sessionId}`);
      if (raw) {
        const draft = JSON.parse(raw);
        if (draft.based_on === (initial?.id || null) && typeof draft.material_id === 'string') saved = draft.material_id;
      }
    } catch { /* Ignore invalid local drafts; never trust a serialized textbook object. */ }
    if (initial && (!saved || saved === initial.id)) { setSelection({session:sessionId,material:initial}); return; }
    setSelection({session:sessionId,material:null});
    if (saved) void api.getCurriculumMaterial(saved).then(result => {
      if (ticket !== request.current) return;
      const material = result?.summary;
      if (material && material.isVisible !== false && (!material.chapter_status || material.chapter_status === 'OK')) {
        setSelection({session:sessionId,material});
      } else setError('之前选择的教材暂不可用，请重新选择。');
    }).catch(() => { if (ticket === request.current) setError('教材恢复失败，请重新选择。'); });
    return () => { request.current++; };
  }, [sessionId, initial?.id]);
  const choose = (material: TextbookSummary) => {
    if (!sessionId) return;
    request.current++;
    setSelection({session:sessionId,material}); setError('');
    try { localStorage.setItem(`zhijuan:textbook-draft:${sessionId}`,JSON.stringify({material_id:material.id,based_on:initial?.id || null})); }
    catch { setError('教材已选中，但浏览器无法保存草稿；刷新后可能需要重选。'); }
  };
  return {chosen:selection.session === sessionId ? selection.material : null, choose, query, setQuery, error};
}
