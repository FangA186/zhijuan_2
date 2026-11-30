"""Session-bound access to generated figures; never expose storage paths."""
from hashlib import sha256
from fastapi import HTTPException


def figure_files(sid, registry):
    return [{'id': aid, 'kind': 'generated', 'name': '题目配图.png', 'version': None,
             'status': 'READY', 'media_type': 'image/png', 'audience': 'student',
             'download_url': f'/v1/workbench/sessions/{sid}/draft-diagrams/{aid}',
             'preview_url': f'/v1/workbench/sessions/{sid}/draft-diagrams/{aid}'}
            for aid in registry]


def read_figure(document, registry, aid, store):
    asset = next((n.get('asset') for n in document['nodes']
                  if n['kind'] == 'image' and (n.get('asset') or {}).get('asset_id') == aid), None)
    saved = registry.get(aid)
    if not asset or not saved:
        raise HTTPException(404, '题目配图不存在或不属于当前试卷')
    if saved['sha256'] != asset['sha256']:
        raise HTTPException(409, '题目配图版本已变化，请刷新')
    try:
        raw = store.read(saved['storage_key'])
    except OSError as exc:
        raise HTTPException(404, '题目配图文件不可用') from exc
    if sha256(raw).hexdigest() != asset['sha256'] or not raw.startswith(b'\x89PNG\r\n\x1a\n'):
        raise HTTPException(409, '题目配图完整性校验失败')
    return raw
