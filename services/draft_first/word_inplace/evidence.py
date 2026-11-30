"""Trusted source evidence: option columns, owned objects, coverage proof, footer parts."""
import re
from io import BytesIO
from zipfile import ZipFile
from .errors import InplaceUnsupported
from .inventory import block_lookup

REL_ATTR = '{http://schemas.openxmlformats.org/officeDocument/2006/relationships}'


def option_evidence(index, sections):
    blocks, counts, suffixes = block_lookup(index), [], []
    for section in sections:
        for question in section['questions']:
            for block_id in question['block_ids']:
                for text in blocks[block_id]['texts']:
                    parts = [part.strip() for part in text.split('\t') if part.strip()]
                    labels = [part[:1] for part in parts if part[:1] in 'ABCDEFGH']
                    payload = any(len(part) > 1 for part in parts)
                    if len(parts) in (2, 4) and payload and len(set(labels)) == len(parts):
                        counts.append(len(parts))
                    found = re.match(r'^\s*\d{1,2}([．.、])', text)
                    if found:
                        suffixes.append(found.group(1))
    variable = sorted(set(counts))
    single = len(counts) >= 2 and len(variable) == 1
    return {'columns': variable[0] if single else None,
            'variable_columns': variable if len(counts) >= 3 and len(variable) > 1 else [],
            'number_suffix': max(set(suffixes), key=suffixes.count) if suffixes else None,
            'question_spacing': None}


def owned_objects(index, block_ids):
    elements = index['elements']['blocks']
    relationship_ids, tables, images, embeddings = set(), 0, 0, 0
    for block_id in block_ids:
        for node in elements[block_id].iter():
            relationship_ids.update(value for key, value in node.attrib.items()
                                    if key.startswith(REL_ATTR))
            local = node.tag.rsplit('}', 1)[-1]
            tables += local == 'tbl'
            images += local in {'blip', 'imagedata'}
            embeddings += local in {'object', 'OLEObject'}
    return {'tables': tables, 'images': images, 'embeddings': embeddings,
            'relationship_ids': sorted(relationship_ids)}


def _frame_row(block_id, owner, frame):
    if block_id in frame['preserve']:
        return {'block_id': block_id, 'action': 'preserve', 'owner': owner,
                'form': frame['preserve'][block_id]['form']}
    if block_id in frame['remove']:
        return {'block_id': block_id, 'action': 'remove', 'owner': 'source_only',
                'reason': frame['remove'][block_id]}
    raise InplaceUnsupported([{'block_id': block_id, 'reason': '保留区区块未分类'}])


def coverage(index, sections, fields, frame):
    metadata_blocks = {field['block_id'] for field in fields}
    owned, rows, seen = set(), [], set()
    for section in sections:
        rows.append({'block_id': section['heading_block_id'], 'action': 'heading',
                     'owner': section['node_id']})
        seen.add(section['heading_block_id'])
        for block_id in section['preamble_block_ids']:
            rows.append(_frame_row(block_id, 'section_preamble', frame))
            seen.add(block_id)
        for question in section['questions']:
            for block_id in question['block_ids']:
                rows.append({'block_id': block_id, 'action': 'replace', 'owner': question['node_id']})
                seen.add(block_id)
                owned.add(block_id)
    for block in index['blocks']:
        if block['block_id'] in metadata_blocks:
            rows.append({'block_id': block['block_id'], 'action': 'metadata',
                         'owner': block['block_id']})
        elif block['block_id'] not in seen:
            rows.append(_frame_row(block['block_id'], 'frame', frame))
    if metadata_blocks & owned:
        raise InplaceUnsupported([{'block_id': '-', 'reason': '卷头段落同时被当作旧题范围'}])
    keys = [row['block_id'] for row in rows]
    if len(set(keys)) != len(keys) or set(keys) != {block['block_id'] for block in index['blocks']}:
        raise InplaceUnsupported([{'block_id': '-', 'reason': '源区块未全部唯一归类'}])
    return rows


def footer_parts(source, index):
    parts = {}
    with ZipFile(BytesIO(source)) as package:
        for name in index['package']['footers']:
            parts[name] = package.read(name)
    return parts
