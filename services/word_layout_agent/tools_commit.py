"""Hard integrity gate and atomic commit for AI Word layout candidates."""
from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path
import re
from zipfile import ZipFile

from docx.oxml.ns import qn
from lxml import etree as ET

from services.draft_first.docx_helpers import assert_docx
from services.draft_first.word_quality import assert_word_output
from .block_map import build_block_map, frozen_block_hashes

_PRIVATE_RE = re.compile(r'(参考答案|评分标准|评分细则|【答案】|【解析】|答案[:：]|解析[:：])')


def _public_content_text(content):
    parts = [content.get('title') or '']
    for node in (content or {}).get('nodes') or []:
        parts.append(node.get('text') or '')
        for extra in (node.get('number_label'), node.get('stem'), node.get('prompt')):
            if isinstance(extra, str):
                parts.append(extra)
    return '\n'.join(parts)


def _assert_no_private_leak(candidate_docx, content, frozen_ids):
    allowed = set(_PRIVATE_RE.findall(_public_content_text(content)))
    with ZipFile(BytesIO(candidate_docx)) as pkg:
        root = ET.fromstring(pkg.read('word/document.xml'))
    body = root.find(qn('w:body'))
    children = [el for el in body if el.tag != qn('w:sectPr')] if body is not None else []
    bmap = build_block_map(candidate_docx, content, frozen_ids=frozen_ids)
    for info in bmap['blocks']:
        if info['zone'] != 'GENERATED_NODE':
            continue
        el = children[info['index']]
        text = ''.join(t.text or '' for t in el.iter(qn('w:t')))
        leaked = [m for m in _PRIVATE_RE.findall(text) if m not in allowed]
        if leaked:
            raise ValueError(f"块 {info['block_id']} 疑似泄露私有答案文本：{leaked[0]}")


def validate_docx_candidate(source_docx, candidate_docx, content, *, scoring=None,
                            preserved_images=0, grid_bound=None, frozen_ids=None,
                            frozen_hashes=None):
    """Run all 4 structural, frozen-template and public-projection gates."""
    assert_docx(candidate_docx)
    assert_word_output(
        source_docx, candidate_docx, content,
        grid_bound=grid_bound, scoring=scoring, preserved_images=preserved_images,
    )
    if frozen_ids and frozen_hashes is not None:
        current = frozen_block_hashes(candidate_docx, frozen_ids)
        if current != frozen_hashes:
            changed = sorted(k for k in frozen_hashes if current.get(k) != frozen_hashes.get(k))
            raise ValueError('冻结原模板区域被修改：' + ','.join(changed[:8]))
    _assert_no_private_leak(candidate_docx, content, frozen_ids)
    bmap = build_block_map(candidate_docx, content, frozen_ids=frozen_ids)
    return {'block_count': bmap['block_count'], 'sha256': sha256(candidate_docx).hexdigest()}


def validate_and_commit(workspace_dir, summary):
    """Validate working.docx against manifest.json and atomically write committed.docx."""
    ws = Path(workspace_dir)
    manifest = json.loads((ws / 'manifest.json').read_text(encoding='utf-8'))
    source_bytes = (ws / manifest['source_docx']).read_bytes()
    working_bytes = (ws / manifest['working_docx']).read_bytes()
    try:
        info = validate_docx_candidate(
            source_bytes, working_bytes, manifest['content'],
            scoring=manifest.get('scoring'),
            preserved_images=int(manifest.get('preserved_images') or 0),
            grid_bound=manifest.get('grid_bound'),
            frozen_ids=manifest.get('frozen_ids'),
            frozen_hashes=manifest.get('frozen_hashes'),
        )
    except Exception as exc:
        return {'committed': False, 'errors': [str(exc)]}
    tmp = ws / 'committed.docx.tmp'
    target = ws / 'committed.docx'
    tmp.write_bytes(working_bytes)
    tmp.replace(target)
    receipt = {
        'committed': True,
        'verified': True,
        'sha256': info['sha256'],
        'block_count': info['block_count'],
        'summary': str(summary or '').strip() or '已完成版式优化',
    }
    (ws / 'commit_receipt.json').write_text(json.dumps(receipt, ensure_ascii=False, indent=2), encoding='utf-8')
    return receipt
