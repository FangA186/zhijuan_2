"""Private strict-support diagnostics: IDs, font/line metadata and fixed reasons only."""
import json
from pathlib import Path
from unittest.mock import patch
from collections import Counter
import sys
ROOT = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(ROOT))
import services.api.settings
from services.api.repositories import PostgresJobRepository
from services.workbench.repository import WorkbenchRepository
from services.template_documents.repository import TemplateDocumentRepository
from services.workbench.native_template_workflow import native_source
from services.reference_layout.native_baseline import student_source_package
from services.reference_layout.native_manifest import source_tree
from services.reference_layout.native_model import NS, q
from services.reference_layout.native_linebox_probe import package, make_probe
from services.reference_layout.native_linebox_flow import flow_signature, column_bounds
from services.reference_layout import native_linebox_pdf as pdf
from services.reference_layout.native_lineboxes import _exact_heights
HERE = Path(__file__).resolve().parent
repo = PostgresJobRepository()
s = WorkbenchRepository(repo).get('90d500d0-2e7a-54d9-b98a-9e1150918887')
native = s['state']['native_template']
source = native_source(TemplateDocumentRepository(repo).get_source_bundle(s['state']['structure']['template_id']))
_, original = source_tree(source)
excluded = {entry['paragraph_id'] for entry in native['manifest']['entries'] if entry['action'] == 'exclude'}
ids = [pid for pid in original if pid not in excluded]
src = student_source_package(source, native['manifest']); candidate = (HERE.parent / 'student.docx').read_bytes()
sf, sr = package(src); af, ar = package(candidate)
sources, targets = sr.findall('.//w:p', NS), ar.findall('.//w:p', NS)
_, source_ids = make_probe(src, ids); _, actual_ids = make_probe(candidate, ids)
with patch.object(pdf, 'PREFIX', 'urn:zhijuan-probe:'):
    before = pdf.measured_lineboxes((HERE / 'source-urn-body-runs-probe.pdf').read_bytes(), source_ids, column_bounds(sr), _exact_heights(sf, sources, ids))
    actual = pdf.measured_lineboxes((HERE / 'actual-urn-body-runs-probe.pdf').read_bytes(), actual_ids, column_bounds(ar), _exact_heights(af, targets, ids))
report = json.loads((HERE / 'grid-helper-report.json').read_text())
output = []
for item in report['skipped_paragraphs']:
    if item['reason'] not in {'UNSUPPORTED_FONT_OR_SPACING', 'UNSUPPORTED_LINEBOX_OR_CROSS_FLOW'}: continue
    pid = item['paragraph_id']; index = ids.index(pid); following = ids[index + 1]
    nodes = (sources[index], targets[index], sources[index + 1], targets[index + 1])
    signatures = [flow_signature(data, node) for data, node in zip((sf, af, sf, af), nodes)]
    measurements = []
    for label, mapping, identifier in [('source', before, pid), ('actual', actual, pid),
                                       ('source_next', before, following), ('actual_next', actual, following)]:
        value = mapping.get(identifier)
        measurements.append({'side': label, 'paragraph_id': identifier,
            'measurement': {k: v for k, v in value.items() if k != 'rectangles'} if value else None})
    font_variants = []
    for node in nodes:
        values = []
        for run in node.findall('w:r', NS):
            if not ''.join(run.xpath('./w:t/text()', namespaces=NS)).strip(): continue
            props = run.find('w:rPr', NS)
            values.append(tuple((tag, tuple(sorted(element.attrib.items())) if element is not None else None)
                for tag in ('rFonts', 'sz', 'szCs', 'position', 'vertAlign', 'spacing', 'w', 'kern')
                for element in [props.find('w:' + tag, NS) if props is not None else None]))
        font_variants.append(len(set(values)))
    output.append({**item, 'next_paragraph_id': following,
        'supported_flow_signature_source_actual_next': [value is not None for value in signatures],
        'source_actual_font_line_signature_equal': signatures[0] == signatures[1],
        'next_font_line_signature_equal': signatures[2] == signatures[3],
        'font_variant_counts_source_actual_next': font_variants, 'measurements': measurements})
(HERE / 'grid-helper-skip-details.json').write_text(json.dumps(output, ensure_ascii=False, indent=2))
print(json.dumps({'counts': dict(Counter(item['reason'] for item in output)),
                  'font_spacing_ids': [item['paragraph_id'] for item in output if item['reason'] == 'UNSUPPORTED_FONT_OR_SPACING'],
                  'linebox_ids': [item['paragraph_id'] for item in output if item['reason'] == 'UNSUPPORTED_LINEBOX_OR_CROSS_FLOW']}))
