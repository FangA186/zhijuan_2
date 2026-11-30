import React, { useEffect, useState } from 'react';
import { api } from '../../../lib/api';
import type { TemplateRecord } from '../../../types/regionalTemplate';
import type { TemplateAssetDetail } from '../../../types/templateDocument';
import { requiredSourcePageKeys, sourcePageKey } from './templateSourceCoverage';

interface Props {
  templateId: string; record: TemplateRecord | null; assetUrls: Record<string, string>; assetDetails: Record<string, TemplateAssetDetail>;
  anchor?: { asset_id: string | null; page: number | null } | null; regionDifference: boolean;
  onSourceAck: (value: boolean) => void; onRegionAck: (value: boolean) => void; onPreviewReady: (value: boolean) => void; sourceAck: boolean; regionAck: boolean;
}
type Asset = { id: string; detail: TemplateAssetDetail };

export const TemplateOriginalPanel: React.FC<Props> = props => {
  const { templateId, record, assetUrls, assetDetails, anchor, regionDifference, onSourceAck, onRegionAck, onPreviewReady, sourceAck, regionAck } = props;
  const assets = Object.entries(assetDetails).map(([id, detail]) => ({ id, detail }));
  const defaultAsset = assets.find(item => item.detail.role === 'document_pdf') || assets.find(item => item.detail.role === 'page_preview') || assets[0];
  const [selectedId, setSelectedId] = useState(defaultAsset?.id || ''); const [page, setPage] = useState(1); const [viewed, setViewed] = useState<Set<string>>(new Set()); const [failed, setFailed] = useState(false);
  const selected = assets.find(item => item.id === selectedId) || defaultAsset;
  useEffect(() => { if (anchor?.page) setPage(anchor.page); if (anchor?.asset_id) setSelectedId(anchor.asset_id); }, [anchor?.asset_id, anchor?.page]);
  useEffect(() => { setFailed(false); if (!anchor || anchor.asset_id !== selectedId) setPage(1); }, [anchor, selectedId]);
  const pages = selected?.detail.page_urls?.length || (selected?.detail.role === 'page_preview' ? 1 : record?.page_count || record?.completeness_evidence?.page_count || 1);
  const hasPagedPreview = Boolean(selected?.detail.page_urls?.length);
  const isPaged = selected?.detail.role === 'document_pdf' || (selected?.detail.role === 'original' && hasPagedPreview);
  const currentPage = Math.min(page, pages);
  const sourceKey = selected ? sourcePageKey(selected.id, selected.detail, isPaged ? currentPage : 1) : '';
  const directUrl = selected && assetUrls[selected.id] ? assetUrls[selected.id] : selected ? api.templateAssetUrl(templateId, selected.id) : '';
  const previewUrl = isPaged
    ? selected.detail.page_urls?.find(item => item.page === currentPage)?.url || api.templatePageUrl(templateId, selected.id, currentPage)
    : directUrl;
  const required = requiredSourcePageKeys(assetDetails);
  const completeEvidence = record?.completeness_evidence;
  const canAcknowledge = Boolean(record && !failed && required.length > 0 && required.every(key => viewed.has(key)) && !completeEvidence?.missing_pages?.length && completeEvidence?.source_complete !== false);
  useEffect(() => onPreviewReady(canAcknowledge), [canAcknowledge, onPreviewReady]);
  const assetLink = (asset: Asset) => api.resolveTemplateUrl(assetUrls[asset.id] || api.templateAssetUrl(templateId, asset.id));

  return <aside aria-label="原卷对照" className="space-y-3">
    <h2 className="text-xs font-bold uppercase tracking-wide text-slate-500">原件对照</h2>
    {!record && <p role="status" className="text-xs text-slate-500">解析完成后载入原卷预览。</p>}
    {assets.length > 0 && <select aria-label="选择原卷内容" value={selected?.id || ''} onChange={event => { setSelectedId(event.target.value); setPage(1); }} className="w-full rounded border px-2 py-1 text-xs">
      {assets.map(item => <option key={item.id} value={item.id}>{item.detail.filename} · {item.detail.role}</option>)}
    </select>}
    {selected && <><p className="break-all text-[11px] text-slate-600">{selected.detail.filename}</p>
      {isPaged && <div className="flex items-center justify-between text-xs"><span>第 {Math.min(page, pages)} / {pages} 页</span><span className="flex gap-2">
        <button type="button" disabled={page <= 1} onClick={() => setPage(value => value - 1)} aria-label="原件上一页">上一页</button><button type="button" disabled={page >= pages} onClick={() => setPage(value => value + 1)} aria-label="原件下一页">下一页</button>
      </span></div>}
      {selected.detail.role === 'original' && <a href={assetLink(selected)} target="_blank" rel="noreferrer" className="text-xs text-indigo-700 underline">打开原始文件</a>}
      {(selected.detail.role !== 'original' || hasPagedPreview) && <img key={sourceKey} src={api.resolveTemplateUrl(previewUrl)} onLoad={() => setViewed(current => new Set(current).add(sourceKey))} onError={() => setFailed(true)} alt={`${selected.detail.filename} 第${page}页`} className="max-h-[70vh] w-full rounded border bg-white object-contain" />}
    </>}
    {record && <div className="space-y-2 border-t pt-3 text-[11px] text-slate-600"><p>原件页数：{completeEvidence?.page_count ?? record.page_count ?? '未知'}；缺页：{completeEvidence?.missing_pages?.join('、') || '未报告'}</p>
      {!canAcknowledge && <p role="status">请逐页打开所有原件页面，完成后才能确认完整性。</p>}
      <label className="flex gap-2"><input type="checkbox" checked={sourceAck} disabled={!canAcknowledge} onChange={event => onSourceAck(event.target.checked)} />我已逐页核对原卷完整性</label>
      {regionDifference && <label className="flex gap-2"><input type="checkbox" checked={regionAck} onChange={event => onRegionAck(event.target.checked)} />我已核对原卷地区差异</label>}
    </div>}
  </aside>;
};
