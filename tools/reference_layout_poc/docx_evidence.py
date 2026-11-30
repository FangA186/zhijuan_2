"""Verify real DOCX editing, preserving original OOXML parts and source media."""
import argparse
import hashlib
import json
from lxml import etree as ET
from pathlib import Path
from zipfile import ZipFile

W = '{http://schemas.openxmlformats.org/wordprocessingml/2006/main}'


def inspect(path):
    with ZipFile(path) as archive:
        root = ET.fromstring(archive.read('word/document.xml'))
        texts = [node.text or '' for node in root.iter(W + 't')]
        media = {name: hashlib.sha256(archive.read(name)).hexdigest()
                 for name in archive.namelist() if name.startswith('word/media/') and not name.endswith('/')}
    return {'text_characters': sum(map(len, texts)), 'text_nodes': len(texts),
            'tables': len(list(root.iter(W + 'tbl'))),
            'ruby_objects': len(list(root.iter(W + 'ruby'))),
            'drawings': len(list(root.iter(W + 'drawing'))),
            'sections': len(list(root.iter(W + 'sectPr'))), 'media': media}


def edit(source, target):
    marker = '（本地可编辑性验证）'
    with ZipFile(source) as original, ZipFile(target, 'w') as edited:
        root = ET.fromstring(original.read('word/document.xml'))
        candidates = [node for node in root.iter(W + 't') if (node.text or '').strip()]
        if not candidates:
            raise ValueError('No real editable text was exported')
        candidates[0].text += marker
        for info in original.infolist():
            payload = (ET.tostring(root, encoding='utf-8', xml_declaration=True)
                       if info.filename == 'word/document.xml' else original.read(info.filename))
            edited.writestr(info, payload)
    with ZipFile(target) as result:
        after = ET.fromstring(result.read('word/document.xml'))
        if marker not in ''.join(node.text or '' for node in after.iter(W + 't')):
            raise AssertionError('Edited text did not survive save and reread')
    return {'source': str(source), 'edited': str(target), 'marker_roundtrip': True,
            'before': inspect(source), 'after': inspect(target),
            'scope': 'one actual text node changed; image-internal text remains raster'}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('source')
    parser.add_argument('target')
    args = parser.parse_args()
    result = edit(Path(args.source), Path(args.target))
    Path(args.target).with_suffix('.edit.json').write_text(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == '__main__':
    main()
