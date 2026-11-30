import { useEffect, useRef, useState } from 'react';
import { api } from '../../lib/api';
import type { TextbookSummary } from '../../types/spec';

/** The API has a limit but no offset. Fetch matching visible records once, then render incrementally. */
export function useFullTextbookCatalogue() {
  const [items, setItems] = useState<TextbookSummary[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  const [activeQuery, setActiveQuery] = useState('');
  const request = useRef(0);
  const lookup = async (query: string) => {
    const text = query.trim();
    const ticket = ++request.current;
    setActiveQuery(text); setError(''); setLoading(true);
    try {
      const result = await api.getCurriculumMaterials({ mode: 'visible', ...(text ? { q: text } : {}) });
      if (ticket === request.current) setItems(result.items);
    } catch {
      if (ticket === request.current) { setItems([]); setError('教材读取失败，请重试。'); }
    } finally { if (ticket === request.current) setLoading(false); }
  };
  useEffect(() => { void lookup(''); return () => { request.current++; }; }, []);
  return { items, loading, error, activeQuery, lookup };
}
