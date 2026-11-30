import type { TemplateAssetDetail } from '../../../types/templateDocument';

export function sourcePageKey(assetId: string, detail: TemplateAssetDetail, page: number): string {
  const preview = detail.page_urls?.find(item => item.page === page)?.preview_asset_id;
  if (preview) return `preview:${preview}`;
  if (detail.role === 'page_preview') return `preview:${assetId}`;
  const source = detail.role === 'document_pdf' ? detail.source_asset_id || assetId : assetId;
  return `source:${source}:${page}`;
}

export function requiredSourcePageKeys(assetDetails: Record<string, TemplateAssetDetail>): string[] {
  const keys = new Set<string>();
  for (const [assetId, detail] of Object.entries(assetDetails)) {
    if (detail.role !== 'original') continue;
    for (const page of detail.page_urls || []) keys.add(sourcePageKey(assetId, detail, page.page));
  }
  return [...keys];
}
