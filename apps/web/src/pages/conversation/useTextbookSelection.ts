// @refresh reset
// Development edits to this custom hook must remount its callers instead of reusing old hook slots.
import { useEffect, useRef, useState } from 'react';
import { api } from '../../lib/api';
import type { TextbookSummary } from '../../types/spec';
import type { GuidanceFields } from './guidanceFacts';

/**
 * Teacher picks the textbook from the full visible catalogue. Subject, grade
 * and term are filled from that choice, never guessed by the program.
 */
export function useTextbookSelection(update: (key: keyof GuidanceFields, value: string) => void, initial?: TextbookSummary | null, controlled?: TextbookSummary | null) {
  const [chosen, setChosen] = useState<TextbookSummary | null>(null);
  const [items, setItems] = useState<TextbookSummary[]>([]);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState('');
  const [query, setQuery] = useState('');
  const request = useRef(0);
  const lookup = async (text = '') => {
    const ticket = ++request.current;
    setError(''); setLoading(true);
    try {
      const result = await api.getCurriculumMaterials({
        mode: 'visible', ...(text.trim() ? { q: text.trim() } : {}), limit: 60,
      });
      if (ticket === request.current) setItems(result.items);
    } catch {
      if (ticket === request.current) setError('教材读取失败，请重试。');
    } finally { if (ticket === request.current) setLoading(false); }
  };
  useEffect(() => {
    if (controlled === undefined) void lookup('');
    return () => { request.current++; };
  }, []);
  const choose = (material: TextbookSummary) => {
    const dims = material.dims || {};
    update('subject_label', dims.zxxxk?.name || '');
    update('grade_label', dims.zxxnj?.name || '');
    update('module', dims.zxxcc?.name || '');
    update('textbook', material.title);
    setChosen(material);
    setError('');
  };
  useEffect(() => { if (controlled === undefined && !chosen && initial) choose(initial); }, [initial?.id]);
  useEffect(() => { if (controlled) choose(controlled); }, [controlled?.id]);
  return { chosen: controlled === undefined ? chosen : controlled, items, loading, error, query, setQuery, lookup, choose };
}
