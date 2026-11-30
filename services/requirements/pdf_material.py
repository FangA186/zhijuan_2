"""Split supplementary PDFs into native text and bound images of the physical pages."""
import hashlib
import pypdfium2 as pdfium


def pages(data):
    with pdfium.PdfDocument(data) as document:
        for number, page in enumerate(document, 1):
            try:
                layer = page.get_textpage()
                try:
                    text = layer.get_text_bounded().strip()
                finally:
                    layer.close()
                images = any(page.get_objects(filter=[pdfium.raw.FPDF_PAGEOBJ_IMAGE]))
                if not text and not images:
                    raise ValueError(f'补充 PDF 第 {number} 页无法读取，请核对原件或补充完整文字')
                yield number, text, images
            finally:
                page.close()


def checked_bytes(store, asset):
    data = store.read(asset['storage_key'])
    if hashlib.sha256(data).hexdigest() != asset['sha256']:
        raise ValueError('补充 PDF 原件已变化，请重新上传')
    return data


def visual_pages(group, original, data, filename):
    previews = {a['asset_id']: a for a in group['assets'] if a.get('role') == 'page_preview'}
    page_refs = {}
    for ref in group.get('preview_pages', []):
        if ref.get('asset_id') == original['asset_id']:
            number = ref['page']
            if number in page_refs:
                raise ValueError(f'{filename} 第 {number} 页有重复预览，请重新解析')
            page_refs[number] = ref.get('preview_asset_id')
    used = set()
    for number, _, has_images in pages(data):
        if has_images:
            preview = previews.get(page_refs.get(number))
            if not preview or preview['asset_id'] in used:
                raise ValueError(f'{filename} 第 {number} 页缺少含图页预览，请重新解析或提供完整文字')
            used.add(preview['asset_id'])
            yield preview, {'file_id': original['asset_id'], 'filename': filename, 'page': number}
