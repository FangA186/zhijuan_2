"""Measure a PDF spread for reflow of the current paper, without reusing question images."""
from hashlib import sha256
from threading import Lock
import numpy as np
import pypdfium2 as pdfium
from services.workbench.upload_source_purposes import primary_original_assets
from services.requirements.catalogue import digest

STRATEGY = "reference_pdf_major_v1"
_pdf_lock = Lock()


def _runs(mask):
    xs = np.flatnonzero(mask)
    return [(int(r[0]), int(r[-1])+1) for r in np.split(xs, np.where(np.diff(xs)>1)[0]+1) if r.size]


def _measure(page):
    width, height = page.get_size()
    if not (150 <= width <= 1600 and 150 <= height <= 1600):
        raise ValueError('PDF 页面尺寸超出可排版范围')
    bitmap = page.render(scale=1000/width)
    try:
        pixels = np.asarray(bitmap.to_pil().convert('L'))
    finally:
        bitmap.close()
    h,w = pixels.shape
    body = pixels[round(.13*h):round(.87*h)] < 205
    density = body.mean(axis=0)
    # A thin divider may split one white gutter in two. Close only narrow spikes.
    blank = density < .008
    for left,right in _runs(~blank):
        if right-left <= 6 and 0 < left and right < w:
            blank[left:right] = True
    gaps = [(l,r) for l,r in _runs(blank) if .35*w < (l+r)/2 < .65*w and .017*w <= r-l <= .15*w
            and density[:l].sum() > 4 and density[r:].sum() > 4]
    if len(gaps)>1:
        raise ValueError('PDF 栏间距不唯一，暂不能可靠还原多栏版式')
    if not gaps and width > height:
        raise ValueError('未能可靠识别横向 PDF 的栏间距')
    occupied = np.flatnonzero(density > .012)
    if len(occupied) < w*.12:
        raise ValueError('PDF 页面有效内容过少，无法判定版式')
    return width,height,pixels,gaps[0] if gaps else None


def _identity_strip(pixels):
    h,w = pixels.shape
    # Look for a ruled identity panel along the left side of the first sheet.
    ink = pixels < 235
    cols = [l for l,r in _runs(ink.sum(axis=0) > h*.48) if .012*w < l < .16*w]
    if len(cols) < 2 or cols[-1]-cols[0] < .03*w:
        return None
    # Horizontal edges span the entire box; these also find its skewed outer edge.
    rows = np.flatnonzero(ink[:,cols[0]:cols[-1]+1].mean(axis=1) > .65)
    if len(rows) < 2 or rows[-1]-rows[0] < h*.48:
        return None
    y1,y2 = int(rows[0]),int(rows[-1])
    edges = np.flatnonzero(ink[max(0,y1-2):y1+3,:cols[-1]+4].any(axis=0))
    if not len(edges):
        return None
    return int(edges[0]),y1,cols[-1]+2,y2


def profile_from_pdf(raw, identity):
    with _pdf_lock, pdfium.PdfDocument(raw) as document:
        if not 1 <= len(document) <= 64:
            raise ValueError('仅支持 1 至 64 页的参考 PDF')
        measured = []
        for page in document:
            try:
                w,h,pixels,gap = _measure(page)
            finally:
                page.close()
            if not measured:
                first,first_gap = pixels,gap
            measured.append((round(w,1),round(h,1),bool(gap)))
    if len(set(measured)) != 1:
        raise ValueError('PDF 各页的纸张或分栏不同，不能套用统一版式')
    w,h,two = measured[0]
    height,width = first.shape
    strip = _identity_strip(first) if two else None
    ink = first < 210
    start = strip[2]+2 if strip else int(width*.02)
    y,x = np.where(ink[int(height*.04):int(height*.95),start:int(width*.98)])
    if not len(x):
        raise ValueError('PDF 首页面缺少可识别内容')
    # Ignore speckle and scanner edges; preserve the printed writing area.
    left,right = np.percentile(x,[.5,99.5])+start
    top,bottom = np.percentile(y,[.5,99.5])+int(height*.04)
    margins = dict(left=max(15,round(left*w/width)),right=max(15,round((width-right)*w/width)),
                   top=max(18,round(top*h/height)),bottom=max(26,round((height-bottom)*h/height)))
    section = dict(page_size_mm=dict(width=w*25.4/72,height=h*25.4/72),
                   orientation='landscape' if w>h else 'portrait', native_columns=2 if two else 1,
                   margins_pt=margins, column_spacing_pt=round((first_gap[1]-first_gap[0])*w/width) if two else 0)
    profile = dict(source=identity,sections=[section],strategy=STRATEGY,status='READY')
    if strip:
        profile['identity_box_pt'] = [round(x*w/width) for x in strip]
    from .pdf_exam_stationery import SOURCE_SHA
    reviewed = identity.get('sha256') == SOURCE_SHA
    if reviewed:
        profile['scan_form'] = 'xinjiang-chinese-reviewed-v3'
    profile['layout_hash'] = digest(profile)
    return dict(source=STRATEGY, layout_status='READY', body_east_asia='ShuS-SC' if reviewed else 'Noto Serif CJK SC', columns=section['native_columns'], layout_profile=profile)


def reference_preferences(structure):
    from services.template_documents.repository import TemplateDocumentRepository
    from services.template_search.storage import TemplateFileStore
    tid = (structure or {}).get('template_id')
    bundle = TemplateDocumentRepository().get_source_bundle(tid) or {}
    originals = primary_original_assets(bundle)
    if len(originals)!=1 or originals[0]['media_type'] not in {'application/pdf', 'image/png', 'image/jpeg'}:
        raise ValueError('请选择一份可读取的PDF或单页图片参考卷')
    asset = originals[0]
    raw = TemplateFileStore().read(asset['storage_key'])
    if sha256(raw).hexdigest()!=asset['sha256']:
        raise ValueError('PDF 原件已变化，请重新核对来源')
    from .raster_reference import as_pdf
    raw = as_pdf(raw, asset['media_type']) if asset['media_type'].startswith('image/') else raw
    result = profile_from_pdf(raw, {'template_id':tid,'asset_id':asset['asset_id'],'sha256':asset['sha256']})
    if asset['media_type'].startswith('image/'):
        result['reference_notes'] = ['图片纸张来自有效扫描分辨率或A4宽度约定，请核对印刷尺寸。']
    return result
