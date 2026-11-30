import { useEffect, useState } from 'react';
import { WorkbenchSelect } from '../../components/WorkbenchSelect';
import type { LayoutCandidatePage, LayoutCorrectionSubmission, LayoutElementCorrection } from '../../types/conversation';

type Setup = { paper: string; columns: number; group: string; evidence: string; order: number; width: number; height: number };
type ElementEdit = { role: string; question_ref: string; handwriting_status: string; exclude_reason: string;
  bbox_normalized?: { x: number; y: number; width: number; height: number } };
const roles = ['unknown', 'question', 'answer_space', 'fixed', 'column', 'excluded'];
const roleLabels: Record<string, string> = { unknown: '待确认', question: '可替换题区', answer_space: '答题区',
  fixed: '固定印刷文字/装饰', column: '栏边界', excluded: '排除手写/旧题' };

function initialBox(element: LayoutElementCorrection, page: LayoutCandidatePage) {
  if (element.bbox_normalized) return element.bbox_normalized;
  const box = element.bbox_px || element.bbox; const size = page.source_pixel_size ||
    (page.page_size_pt ? [page.page_size_pt.width || 0, page.page_size_pt.height || 0] : [0, 0]);
  return box && size[0] && size[1] ? { x: box.x / size[0], y: box.y / size[1],
    width: box.width / size[0], height: box.height / size[1] } : undefined;
}

export function ReferenceLayoutCorrections({ pages, busy, onSave, orderSuggestions = [], sourceNames = {} }: {
  pages: LayoutCandidatePage[]; busy: boolean; onSave: (pages: LayoutCorrectionSubmission[]) => Promise<void>;
  orderSuggestions?: { asset_id: string; proposed_order: number; first_question_number_candidate?: number | null }[];
  sourceNames?: Record<string, string>;
}) {
  const [setups, setSetups] = useState<Record<number, Setup>>({});
  const [elements, setElements] = useState<Record<string, ElementEdit>>({});
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState('');
  useEffect(() => {
    setSetups(Object.fromEntries(pages.map((page, index) => {
      const number = page.page || index + 1;
      return [number, { paper: page.paper || 'ORIGINAL_RATIO', columns: page.columns || 1,
        group: page.physical_page_group || `page-${number}`, evidence: page.physical_measurement_evidence || '',
        order: page.page_order || number, width: page.physical_width_mm || 210, height: page.physical_height_mm || 297 }];
    })));
    setElements(Object.fromEntries(pages.flatMap((page, index) => (page.elements || []).map(element => {
      const key = `${page.page || index + 1}:${element.id}`;
      return [key, { role: element.role || 'unknown', question_ref: element.question_ref || '',
        handwriting_status: element.handwriting_status || 'unknown', exclude_reason: element.reviewed?.exclude_reason || '',
        bbox_normalized: initialBox(element, page) }];
    }))));
    setError('');
  }, [pages]);
  const updateSetup = (number: number, patch: Partial<Setup>) => setSetups(current => ({ ...current, [number]: { ...current[number], ...patch } }));
  const updateElement = (key: string, patch: Partial<ElementEdit>) => setElements(current => ({ ...current, [key]: { ...current[key], ...patch } }));
  const submission = (): LayoutCorrectionSubmission[] => pages.map((page, index) => {
    const number = page.page || index + 1; const setup = setups[number];
    return { page: number, page_order: setup.order, paper: setup.paper, columns: setup.columns,
      physical_width_mm: setup.paper === 'CUSTOM_MEASURED' ? setup.width : undefined,
      physical_height_mm: setup.paper === 'CUSTOM_MEASURED' ? setup.height : undefined,
      physical_page_group: setup.group, paper_evidence: setup.evidence || undefined,
      elements: (page.elements || []).map(element => {
        const value = elements[`${number}:${element.id}`];
        return { id: element.id, role: value.role, question_ref: value.question_ref || undefined,
          bbox_normalized: value.bbox_normalized, handwriting_status: value.handwriting_status,
          exclude_reason: value.exclude_reason || undefined };
      }) };
  });
  const suggested = [...orderSuggestions].sort((a, b) => a.proposed_order - b.proposed_order);
  const pageAssets = pages.map(page => page.source_page?.asset_id || '');
  const canApplyOrder = suggested.length === pages.length && pageAssets.every(Boolean)
    && new Set(pageAssets).size === pages.length && suggested.every(row => pageAssets.includes(row.asset_id));
  const applySuggestedOrder = () => setSetups(current => Object.fromEntries(pages.map((page, index) => {
    const number = page.page || index + 1;
    const hint = suggested.find(row => row.asset_id === page.source_page?.asset_id);
    return [number, { ...(current[number] || {} as Setup), order: hint?.proposed_order || current[number]?.order || number }];
  })));
  const save = () => {
    setSaving(true); setError('');
    void onSave(submission()).catch(reason => setError(reason instanceof Error ? reason.message : '候选修订失败'))
      .finally(() => setSaving(false));
  };
  return <div className="mt-3 rounded-lg border bg-white p-3">
    <p className="font-medium">逐页、逐区域核对候选</p>
    <p className="mt-1 text-amber-900">坐标按当前页图像比例编辑。未选择纸张依据的区域只能预览，不能锁定；排除的手写或旧题内容不会进入新卷。</p>
    {suggested.length > 0 && <div className="mt-2 rounded border border-slate-200 bg-slate-50 p-2">
      <p>依据原卷题号给出的页序建议：{suggested.map(row => `${sourceNames[row.asset_id] || `来源文件${row.proposed_order}`}${row.first_question_number_candidate ? `（约第${row.first_question_number_candidate}题）` : ''}`).join(' → ')}</p>
      <p className="mt-1 text-[10px] text-slate-600">应用建议只调整版式页序，不改变原件清单顺序或来源文件哈希。</p>
      <button type="button" disabled={!canApplyOrder || busy || saving} onClick={applySuggestedOrder}
        className="mt-1 rounded border border-slate-300 bg-white px-2 py-1 font-medium disabled:opacity-40">应用建议页序</button>
    </div>}
    <div className="mt-2 space-y-3">{pages.map((page, index) => {
      const number = page.page || index + 1; const setup = setups[number] || { paper: 'ORIGINAL_RATIO', columns: 1, group: `page-${number}`, evidence: '', order: number, width: 210, height: 297 };
      const peers = pages.filter(other => (other.source_page?.asset_id || `page:${other.page}`) ===
        (page.source_page?.asset_id || `page:${page.page}`)).map(other => other.page || 0);
      return <details key={number} open={index === 0} className="rounded border p-2">
        <summary className="cursor-pointer font-medium">候选页 {number} · {page.elements.length} 个区域</summary>
        <div className="mt-2 grid gap-2 md:grid-cols-4">
          <label>最终页序<input type="number" min={1} value={setup.order} onChange={e => updateSetup(number, { order: Number(e.target.value) })} className="mt-1 w-full rounded border px-2 py-1" /></label>
          <label>页面分组（同组会合并）<input value={setup.group} onChange={e => updateSetup(number, { group: e.target.value })} className="mt-1 w-full rounded border px-2 py-1" /></label>
          <label>候选纸型<WorkbenchSelect ariaLabel="候选纸型" value={setup.paper} compact className="mt-1"
            options={[{ value: 'ORIGINAL_RATIO', label: '按原图比例预览' }, { value: 'A3_LANDSCAPE', label: 'A3 横向' }, { value: 'A3_PORTRAIT', label: 'A3 纵向' }, { value: 'A4_LANDSCAPE', label: 'A4 横向' }, { value: 'A4_PORTRAIT', label: 'A4 纵向' }, { value: 'CUSTOM_MEASURED', label: '自定义实测尺寸' }]}
            onChange={v => updateSetup(number, { paper: v })} /></label>
          <label>纸张依据<WorkbenchSelect ariaLabel="纸张依据" disabled={setup.paper === 'ORIGINAL_RATIO'} value={setup.evidence} compact className="mt-1"
            options={[{ value: '', label: '未确认' }, { value: 'identified_standard', label: '我已确认标准纸型' }, { value: 'measured_ruler', label: '我已用尺测量' }, { value: 'source_specification', label: '我已核对原件规格' }]}
            onChange={v => updateSetup(number, { evidence: v })} /></label>
          {setup.paper === 'CUSTOM_MEASURED' && <>
            <label>实测宽度（毫米）<input type="number" min={70} max={1000} step={0.1} value={setup.width}
              onChange={e => updateSetup(number, { width: Number(e.target.value) })} className="mt-1 w-full rounded border px-2 py-1" /></label>
            <label>实测高度（毫米）<input type="number" min={70} max={1000} step={0.1} value={setup.height}
              onChange={e => updateSetup(number, { height: Number(e.target.value) })} className="mt-1 w-full rounded border px-2 py-1" /></label>
          </>}
        </div>
        {peers.length > 1 && <p className="mt-1 text-[11px] text-slate-600">同一照片有 {peers.length} 个裁切候选；需要合并时，把对应候选填写为相同页面分组。</p>}
        <div className="mt-2 space-y-1">{page.elements.map(element => {
          const key = `${number}:${element.id}`; const value = elements[key] || { role: 'unknown', question_ref: '', handwriting_status: 'unknown', exclude_reason: '' };
          return <details key={key} className="rounded border border-slate-200 px-2 py-1">
            <summary className="cursor-pointer text-[11px]">{element.id} · {element.type} · 原识别置信度 {element.confidence ?? '未知'}</summary>
            <div className="grid gap-2 py-2 sm:grid-cols-3">
              <label>区域用途<WorkbenchSelect ariaLabel="区域用途" value={value.role} compact className="mt-1"
                options={roles.map(role => ({ value: role, label: roleLabels[role] }))}
                onChange={v => updateElement(key, { role: v })} /></label>
              <label>题区编号 / 对应题号<input value={value.question_ref} onChange={e => updateElement(key, { question_ref: e.target.value })}
                disabled={!['question', 'answer_space'].includes(value.role)} className="mt-1 w-full rounded border px-2 py-1 disabled:bg-slate-100" /></label>
              <label>印刷/手写状态<WorkbenchSelect ariaLabel="印刷/手写状态" value={value.handwriting_status} compact className="mt-1"
                options={[{ value: 'unknown', label: '未确认' }, { value: 'print', label: '印刷内容' }, { value: 'handwritten', label: '手写内容' }, { value: 'mixed', label: '印刷/手写混合' }, { value: 'not_applicable', label: '无文字/线框' }]}
                onChange={v => updateElement(key, { handwriting_status: v })} /></label>
              {(['x', 'y', 'width', 'height'] as const).map(coordinate => <label key={coordinate}>{coordinate}（0–1比例）
                <input type="number" min={0} max={1} step={0.001} value={value.bbox_normalized?.[coordinate] ?? ''}
                  onChange={e => updateElement(key, { bbox_normalized: { ...(value.bbox_normalized || { x: 0, y: 0, width: 0.01, height: 0.01 }),
                    [coordinate]: Number(e.target.value) } })} className="mt-1 w-full rounded border px-2 py-1" /></label>)}
              {value.role === 'excluded' && <label>排除原因<input value={value.exclude_reason} onChange={e => updateElement(key, { exclude_reason: e.target.value })}
                placeholder="手写批注 / 旧题内容 / 无关区域" className="mt-1 w-full rounded border px-2 py-1" /></label>}
            </div>
          </details>;
        })}</div>
      </details>;
    })}</div>
    {error && <p role="alert" className="mt-2 text-rose-800">{error}</p>}
    <button type="button" disabled={busy || saving} onClick={save}
      className="mt-3 rounded bg-zinc-900 px-3 py-1.5 font-semibold text-white disabled:opacity-40">保存逐项修订并生成同页候选预览</button>
  </div>;
}
