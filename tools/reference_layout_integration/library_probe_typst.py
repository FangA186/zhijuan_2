"""Render the existing public layout-content contract, never pretend to parse DOCX."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess
from xml.etree import ElementTree as ET
from zipfile import ZipFile


def literal(value):
    return json.dumps(str(value), ensure_ascii=False)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--source-docx', required=True, type=Path)
    parser.add_argument('--public-content', required=True, type=Path)
    parser.add_argument('--typst', required=True, type=Path)
    parser.add_argument('--output', required=True, type=Path)
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=True)
    content = json.loads(args.public_content.read_text())
    if not isinstance(content.get('questions'), list):
        raise ValueError('Existing renderer contract requires questions list')
    ns = {'w': 'http://schemas.openxmlformats.org/wordprocessingml/2006/main'}
    with ZipFile(args.source_docx) as archive:
        section = ET.fromstring(archive.read('word/document.xml')).find('.//w:sectPr', ns)
    w = '{' + ns['w'] + '}'
    size, margins, cols = (section.find('w:' + name, ns) for name in ['pgSz', 'pgMar', 'cols'])
    width, height = int(size.get(w+'w'))/20, int(size.get(w+'h'))/20
    margin = {name: int(margins.get(w+name))/20 for name in ['top','right','bottom','left']}
    lines = [f'#set page(width: {width}pt, height: {height}pt, margin: (' + ', '.join(f'{k}: {v}pt' for k,v in margin.items()) + '))',
             '#set text(font: "Songti SC", size: 12pt)',
             '#text(' + literal(content.get('fields', {}).get('title', '')) + ')',
             f'#columns({int(cols.get(w+"num", "1"))}, gutter: {int(cols.get(w+"space", "0"))/20}pt)[']
    for text in content.get('materials', {}).values():
        lines.append('#text(' + literal(text) + ')\n#parbreak()')
    for question in content['questions']:
        lines.append('#text(' + literal(question['text']) + ')\n#parbreak()')
        for _ in range(int(question.get('answer_space_lines', 0))):
            lines.append('#line(length: 95%, stroke: 0.3pt)\n#v(14pt)')
    lines.append(']')
    source = args.output / 'public-content.typ'
    source.write_text('\n'.join(lines))
    completed = subprocess.run([str(args.typst.resolve()), 'compile', str(source.resolve()),
                               str((args.output/'public-content.pdf').resolve())], capture_output=True, text=True, timeout=60)
    (args.output / 'compile.log').write_text(completed.stdout + completed.stderr)
    result = {'engine': 'typst', 'returncode': completed.returncode,
              'source_reference_sha256': hashlib.sha256(args.source_docx.read_bytes()).hexdigest(),
              'input_scope': 'Explicit public contract fixture, not teacher private source wording or production generation.',
              'capability': 'PDF output only; no DOCX parsing or native DOCX output',
              'observed_paper_pt': [width,height], 'columns': int(cols.get(w+'num','1')),
              'incompatibilities': ['Does not populate source_bundle segments/assets or reference_layout source IDs/bboxes.',
                                   'Cannot replace source_conversion same-source DOCX PDF; this is re-typesetting public content.',
                                   'Current flat text renderer contract loses structured math/image/table objects; adapter must reject or support them explicitly.',
                                   'No original page anchors or question-region binding supplied, so no source-fidelity claim.']}
    (args.output / 'result.json').write_text(json.dumps(result, ensure_ascii=False, indent=2))
    if completed.returncode:
        raise RuntimeError('Real Typst compilation failed; see compile.log')
    print('PDF_RENDERED_NOT_SOURCE_LAYOUT_PASS')


if __name__ == '__main__':
    main()
