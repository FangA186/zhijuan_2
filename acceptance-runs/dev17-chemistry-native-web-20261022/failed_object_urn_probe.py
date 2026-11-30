"""Private exact source-object URN probe, usable only after zero-ink verification."""
from io import BytesIO
from zipfile import ZipFile, ZIP_DEFLATED
from lxml import etree as ET
from .native_manifest import source_tree
from .native_model import NS, q


def probe_equation_runs(source):
    root, paragraphs = source_tree(source)
    with ZipFile(BytesIO(source)) as package: entries = {n: package.read(n) for n in package.namelist()}
    relpath = 'word/_rels/document.xml.rels'
    rels = ET.fromstring(entries[relpath]); ids = {x.get('Id') for x in rels}
    rows = []
    for identifier, paragraph in paragraphs.items():
        for run_index, run in enumerate(paragraph.findall(q('r')), 1):
            if not list(run.iter(q('object'))): continue
            if run.findall(q('t')): raise ValueError('NORMALIZATION_PROBE_MIXED_RUN_UNSUPPORTED')
            rid = 'normalizationProbe' + str(len(rows) + 1)
            if rid in ids: raise ValueError('NORMALIZATION_PROBE_ID_COLLISION')
            uri = f'urn:zhijuan:private-normalization:{identifier}:r{run_index}'
            link = ET.Element(q('hyperlink'), {'{%s}id' % NS['r']: rid})
            index = paragraph.index(run); paragraph.remove(run); link.append(run); paragraph.insert(index, link)
            ET.SubElement(rels, '{http://schemas.openxmlformats.org/package/2006/relationships}Relationship',
                Id=rid, Type='http://schemas.openxmlformats.org/officeDocument/2006/relationships/hyperlink',
                Target=uri, TargetMode='External')
            rows.append({'paragraph_id': identifier, 'run_index': run_index, 'uri': uri})
    entries['word/document.xml'] = ET.tostring(root); entries[relpath] = ET.tostring(rels)
    output = BytesIO()
    with ZipFile(output, 'w', ZIP_DEFLATED) as package:
        for name, data in entries.items(): package.writestr(name, data)
    return output.getvalue(), rows
