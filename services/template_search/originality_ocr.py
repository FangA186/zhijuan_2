"""Private originality text from a complete, hash-matched saved OCR bundle."""
import hashlib
from services.workbench.upload_source_purposes import primary_original_assets


def saved_ocr_text(bundle,file_items):
    if not bundle or not bundle.get('complete') or bundle.get('errors'):raise ValueError('原件OCR包未完成')
    originals=primary_original_assets(bundle)
    if [a['sha256'] for a in originals]!=[hashlib.sha256(raw).hexdigest() for _,raw in file_items]:
        raise ValueError('原创性OCR原件身份不一致')
    layout=bundle.get('reference_layout') or {};pages=layout.get('pages') or []
    if not pages or len(pages)!=len(bundle.get('pages') or []):raise ValueError('原创性OCR页数不完整')
    lines=[]
    for page in pages:
        texts=[e['text'] for e in page.get('elements',[]) if e.get('type')=='text' and e.get('text','').strip()]
        if not texts:
            texts=[s['text'] for s in bundle.get('segments',[]) if s.get('page')==page['page']
                and s.get('kind')=='text' and s.get('text','').strip()]
        if not texts:raise ValueError('原创性OCR存在空白未核对页面')
        lines.extend(texts)
    return '\n'.join(lines)
