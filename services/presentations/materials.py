"""Immutable local-teacher uploads. Job briefs carry opaque IDs and roles only."""
from hashlib import sha256
import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory
from uuid import UUID, uuid4
from services.upload_limits import MAX_FILE_BYTES, MAX_TOTAL_BYTES
from .material_input import FORMATS, prepare
from .package import ROOT

STORE = ROOT / '.runtime/presentation-materials'
ROLES = {'reference','requirements','template'}


def save(name, raw):
    if not raw or len(raw)>MAX_FILE_BYTES:
        raise ValueError('文件为空或超过 50MB')
    if Path(name).name != name or len(name)>255 or any(ord(c)<32 or c=='\\' for c in name):
        raise ValueError('文件名无效')
    ext = Path(name).suffix.lower()
    if ext not in FORMATS:
        raise ValueError('支持 PPT、PPTX、DOC、DOCX、PDF 或 TXT')
    data, fmt, text, slides = prepare(raw, ext)
    ident = str(uuid4())
    receipt = {'id':ident,'name':name,'size':len(raw),'format':fmt[1:],'slides':slides}
    STORE.mkdir(mode=0o700, parents=True, exist_ok=True)
    with TemporaryDirectory(dir=STORE) as temp:
        folder = Path(temp)/'ready'
        folder.mkdir(mode=0o700)
        (folder/('source'+fmt)).write_bytes(data)
        if raw != data:
            (folder/('original'+ext)).write_bytes(raw)
        text_data = text.encode('utf-8')
        (folder/'content.txt').write_bytes(text_data)
        (folder/'metadata.json').write_text(json.dumps({**receipt,'sha256':sha256(data).hexdigest(),
            'original_hash':sha256(raw).hexdigest(),'text_hash':sha256(text_data).hexdigest()},ensure_ascii=False),encoding='utf-8')
        os.rename(folder,STORE/ident)
    return receipt


def _metadata(ident):
    try:
        if str(UUID(ident)) != ident:
            raise ValueError
        return json.loads((STORE/ident/'metadata.json').read_text(encoding='utf-8'))
    except (ValueError,OSError) as exc:
        raise ValueError('附件不存在或已失效，请重新上传') from exc


def resolve(refs):
    if len(refs)>10 or len({r['id'] for r in refs})!=len(refs):
        raise ValueError('一次最多使用 10 个不同附件')
    if sum(r['role']=='template' for r in refs)>1:
        raise ValueError('一次只能使用一个版式模板')
    items = []
    for ref in refs:
        meta = _metadata(ref['id'])
        if ref['role'] not in ROLES or (ref['role']=='template' and meta['format']!='pptx'):
            raise ValueError('版式模板须为 PPT 或 PPTX；其他文件可用作参考内容或制作要求')
        items.append({**meta,'role':ref['role']})
    if sum(m['size'] for m in items)>MAX_TOTAL_BYTES:
        raise ValueError('附件总大小超过 50MB')
    return items


def stage(brief, folder):
    files = []
    template_hash = None
    for i,meta in enumerate(resolve(brief.get('materials',[])),1):
        src = STORE/meta['id']
        raw = (src/('source.'+meta['format'])).read_bytes()
        text = (src/'content.txt').read_bytes()
        if sha256(raw).hexdigest()!=meta['sha256'] or sha256(text).hexdigest()!=meta['text_hash']:
            raise ValueError('PRESENTATION_MATERIAL_CHANGED')
        stem = f"file-{i:02d}"
        original = stem+'.'+meta['format']
        content = stem+'-text.txt'
        (folder/original).write_bytes(raw)
        (folder/content).write_bytes(text)
        files.append({'name':meta['name'],'role':meta['role'],'file':'materials/'+original,
                      'extracted_text':'materials/'+content})
        if meta['role']=='template':
            template_hash = meta['sha256']
    if files:
        (folder/'attachments.json').write_text(json.dumps(files,ensure_ascii=False),encoding='utf-8')
    return template_hash
