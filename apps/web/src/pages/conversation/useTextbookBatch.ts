import { useEffect, useRef, useState } from 'react';
import { api } from '../../lib/api';
import type { SelectedTextbook, TextbookScopeRequest } from '../../types/curriculumSelection';
import type { TextbookSummary } from '../../types/spec';
import type { PresetBook } from './examTextbookPresets';
import { leafIds } from './chapterCheckboxes';

export function useTextbookBatch(books: SelectedTextbook[], onSave: (items: TextbookScopeRequest[]) => Promise<boolean>) {
  const [pending, setPending] = useState<TextbookSummary[]>([]);
  const [reading, setReading] = useState(false);
  const [message, setMessage] = useState('');
  const mounted = useRef(false);
  useEffect(() => {
    mounted.current = true;
    return () => { mounted.current = false; };
  }, []);
  const savedIds = new Set(books.map(b => b.material_id));
  const candidates = pending.filter(m => !savedIds.has(m.id));
  const subject = (books[0] || candidates[0])?.dims?.zxxxk?.name;

  function reason(material: TextbookSummary) {
    if (savedIds.has(material.id)) return '已添加';
    if (subject && subject !== material.dims?.zxxxk?.name) return '仅可组合' + subject + '教材';
    if (material.chapter_status && material.chapter_status !== 'OK') return '目录不可用';
    if (books.length + candidates.length >= 30 && !candidates.some(m => m.id === material.id)) return '最多选30本';
    return '';
  }
  function toggle(material: TextbookSummary) {
    if (reading || reason(material)) return;
    setPending(previous => previous.some(m => m.id === material.id)
      ? previous.filter(m => m.id !== material.id) : [...previous, material]);
    setMessage('');
  }
  function forget(id: string) {
    setPending(previous => previous.filter(book => book.id !== id));
  }
  async function save(preset?: PresetBook[]) {
    const toLoad = preset ?? candidates;
    if (reading || !toLoad.length) return false;
    setReading(true);
    setMessage('');
    try {
      const rows: TextbookScopeRequest[] = preset ? [] : books.map(({material_id,node_ids,catalogue_hash}) => ({material_id,node_ids,catalogue_hash}));
      for (const book of toLoad) {
        const result = await api.getMaterialChapterTree(book.id);
        if (!mounted.current) return false;
        const chapters = result?.chapters || [];
        const unitIds = 'unitIds' in book ? book.unitIds : undefined;
        const units = unitIds ? chapters.filter(node => unitIds.includes(node.id)) : chapters;
        if (unitIds && units.length !== unitIds.length) throw Error('教材目录已变化，请手动选择对应章节。');
        const ids = leafIds(units);
        if (!ids.length || !result?.catalogue_hash) throw Error('无法确认《' + book.title + '》的目录，请重试或取消勾选。');
        rows.push({material_id:book.id,node_ids:ids,catalogue_hash:result.catalogue_hash});
      }
      if (rows.reduce((sum, row) => sum + row.node_ids.length, 0) > 1000) {
        throw Error('范围超过1000个章节，请减少整册数量，或点开教材按章节添加。');
      }
      if (!await onSave(rows)) return false;
      setPending([]);
      return true;
    } catch (error) {
      if (mounted.current) setMessage(error instanceof Error ? error.message : '读取目录失败，请重试。');
      return false;
    } finally {
      if (mounted.current) setReading(false);
    }
  }
  return {candidates, savedIds, reason, toggle, forget, reading, message, save};
}
