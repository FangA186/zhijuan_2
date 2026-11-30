"""Read-only mapping feasibility against existing source_bundle segment semantics."""
import argparse
from collections import defaultdict
import hashlib
import io
import json
from pathlib import Path
import posixpath
import re
from xml.etree import ElementTree as ET
from zipfile import ZipFile

from PIL import Image
from services.template_documents.source_coverage import WORD, _paragraph_text
from services.template_documents.source_tables import table_cells

REL = '{http://schemas.openxmlformats.org/officeDocument/2006/relationships}'
DRAWING = '{http://schemas.openxmlformats.org/drawingml/2006/main}'


def normalized(text):
    return re.sub(r'\s+', '', text or '')


def pixel_hash(data):
    with Image.open(io.BytesIO(data)) as image:
        return hashlib.sha256(image.convert('RGB').tobytes()).hexdigest()


def source_facts(path):
    raw = path.read_bytes()
    digest = hashlib.sha256(raw).hexdigest()
    prefix = f'f1-{digest[:10]}'
    segments, images, tables = [], [], []
    with ZipFile(io.BytesIO(raw)) as archive:
        root = ET.fromstring(archive.read('word/document.xml'))
        cells = table_cells(root, prefix)
        relationships = {n.get('Id'): posixpath.normpath('word/' + n.get('Target', ''))
                         for n in ET.fromstring(archive.read('word/_rels/document.xml.rels'))
                         if n.get('TargetMode') != 'External'}
        for index, paragraph in enumerate(root.iter(WORD + 'p'), 1):
            text = _paragraph_text(paragraph).strip()
            sid = f'{prefix}-xml-p{index}'
            if text:
                segments.append({'source_id': sid, 'paragraph_id': f'xml-p{index}', 'kind': 'text',
                    'asset_id': 'probe-original-' + digest, 'page': None, 'bbox': None,
                    'text': text, 'asset_ref': None,
                    **({'table_cell': cells[id(paragraph)]} if id(paragraph) in cells else {})})
            for number, blip in enumerate(paragraph.iter(DRAWING + 'blip'), 1):
                target = relationships.get(blip.get(REL + 'embed'))
                if not target or target not in archive.namelist():
                    continue
                data = archive.read(target)
                images.append({'source_id': f'{sid}-i{number}', 'paragraph_id': f'xml-p{index}',
                    'relationship_id': blip.get(REL + 'embed'), 'target': target,
                    'sha256': hashlib.sha256(data).hexdigest(), 'pixel_sha256': pixel_hash(data),
                    'kind': 'image', 'asset_ref': 'probe-image-' + hashlib.sha256(data).hexdigest(),
                    'page': None, 'bbox': None})
        paragraph_ids = {id(p): f'{prefix}-xml-p{n}' for n,p in enumerate(root.iter(WORD+'p'),1)}
        for index, table in enumerate(root.iter(WORD + 'tbl'), 1):
            tables.append({'table_id': f'{prefix}-t{index}',
                'source_ids': [paragraph_ids[id(p)] for p in table.iter(WORD+'p') if _paragraph_text(p).strip()],
                'rows': [['\n'.join(_paragraph_text(p) for p in cell.findall(WORD+'p')) for cell in row.findall(WORD + 'tc')]
                         for row in table.findall(WORD + 'tr')],
                'merged_cell_count': sum(n.tag in {WORD+'gridSpan', WORD+'vMerge', WORD+'hMerge'} for n in table.iter()),
                'existing_source_tables_cell_metadata_supported': any(v['id'] == f'{prefix}-t{index}' for v in cells.values())})
        sections = [ET.tostring(n, encoding='unicode') for n in root.iter(WORD + 'sectPr')]
    return {'input': str(path), 'source_sha256': digest, 'segments': segments, 'images': images,
            'tables': tables, 'sections': sections,
            'id_scope': 'Probe IDs follow source_docx numbering; asset IDs are explicit probe placeholders, never DB records.'}


def map_items(source, observed):
    by_text = defaultdict(list)
    for index, segment in enumerate(source['segments']):
        by_text[normalized(segment['text'])].append((index, segment))
    native_text = '\n'.join(item.get('text', '') for item in observed['items'])
    native_tables = [item for item in observed['items'] if item.get('kind') == 'table']
    native_text += '\n' + '\n'.join(str(cell) for t in native_tables for row in t.get('rows', []) for cell in row)
    mappings, covered, native_images = [], set(), []
    last_index, inversions = -1, []
    for item in observed['items']:
        matches = by_text.get(normalized(item.get('text', '')), [])
        mapped = [s['source_id'] for _, s in matches] if len(matches) == 1 else []
        if mapped:
            index = matches[0][0]
            if index < last_index:
                inversions.append({'native_id': item['native_id'], 'source_index': index, 'previous': last_index})
            last_index = index
            covered.update(mapped)
        row = {'native_id': item['native_id'], 'kind': item['kind'], 'source_ids': mapped,
               'candidate_count': len(matches), 'page': None, 'bbox': None,
               'mapping_rule': 'unique_normalized_text' if mapped else 'UNRESOLVED_NO_FABRICATION'}
        if item.get('kind') == 'table':
            native_cells = {normalized(str(c)) for r in item.get('rows', []) for c in r if normalized(str(c))}
            candidates = [t for t in source['tables'] if {normalized(c) for r in t['rows'] for c in r if normalized(c)} == native_cells]
            row.update(source_table_candidates=[t['table_id'] for t in candidates],
                       source_ids=candidates[0]['source_ids'] if len(candidates)==1 else [],
                       table_mapping_rule='unique_cell_text_set_candidate_not_geometry_certificate',
                       native_merge_metadata_present=bool(item.get('table_data') or item.get('native_cell_spans')))
        if item.get('kind') == 'image':
            path = item.get('image_path')
            digest = pixel_hash(Path(path).read_bytes()) if path and Path(path).is_file() else None
            candidates = [s for s in source['images'] if digest and s['pixel_sha256'] == digest]
            row.update(source_ids=[s['source_id'] for s in candidates], image_payload_available=bool(digest))
            native_images.append(row)
        mappings.append(row)
    missing = [s['source_id'] for s in source['segments'] if normalized(s['text']) not in normalized(native_text)]
    return {'schema_version': 1, 'status': 'REVIEW', 'engine': observed['engine'],
            'engine_version': observed['version'], 'source_sha256': source['source_sha256'],
            'input_source_counts': {'nonempty_paragraphs': len(source['segments']), 'tables': len(source['tables']), 'images': len(source['images'])},
            'native_counts': {'items': len(observed['items']), 'tables': len(native_tables), 'images': len(native_images)},
            'mapping': mappings, 'unrepresented_source_paragraphs': missing,
            'exact_unique_paragraphs_linked': len(covered), 'reading_order_inversion_candidates': inversions,
            'source_images_without_pixel_match': [s['source_id'] for s in source['images']
                if not any(s['source_id'] in n['source_ids'] for n in native_images)],
            'page_and_geometry_mapping': 'UNRESOLVED for native DOCX; must retain existing source_conversion rendering and OOXML anchors.',
            'limits': ['No complete=true from text coverage alone.', 'Matching text/images cannot recover original XML paragraph identity if content is duplicated.',
                       'Source answer removal and new student content are outside preprocessing feasibility.']}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--source', required=True, type=Path)
    parser.add_argument('--observed', type=Path)
    parser.add_argument('--output', required=True, type=Path)
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=True)
    source = source_facts(args.source)
    (args.output / 'source-contract.json').write_text(json.dumps(source, ensure_ascii=False, indent=2))
    if args.observed:
        mapped = map_items(source, json.loads(args.observed.read_text()))
        (args.output / 'contract-mapping.json').write_text(json.dumps(mapped, ensure_ascii=False, indent=2))
        print(json.dumps({k: v for k, v in mapped.items() if k in ['native_counts', 'input_source_counts', 'exact_unique_paragraphs_linked']}, ensure_ascii=False))


if __name__ == '__main__':
    main()
