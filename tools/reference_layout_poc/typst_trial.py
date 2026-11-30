"""Compile genuine parsed blocks with Typst; companion DOCX is Zhijuan supplied."""
import argparse
import copy
import json
import os
import subprocess
from pathlib import Path

from tools.reference_layout_poc.flow_docx import export_blocks
from tools.reference_layout_poc.poc_paths import ROOT, progress


def literal(value):
    return json.dumps(str(value), ensure_ascii=False)


def source_for(blocks, directory):
    lines = ['#set page(paper: "a4", margin: 18mm)',
             '#set text(font: "Songti SC", size: 11pt)',
             '#set par(leading: 0.8em)', '// Zhijuan flow mapping; not a source layout replica.']
    for block in blocks:
        kind = block.get('kind')
        if kind == 'page_break':
            lines.append('#pagebreak()')
        elif kind == 'image':
            relative = os.path.relpath(block['path'], directory)
            lines.append(f'#image({literal(relative)}, width: 100%)')
        elif kind == 'table':
            rows = block.get('rows', [])
            if rows:
                columns = max(map(len, rows))
                cells = [literal(row[i] if i < len(row) else '') for row in rows for i in range(columns)]
                lines.append(f'#table(columns: {columns}, ' + ', '.join(f'[{"#text("+cell+")"}]' for cell in cells) + ')')
        elif block.get('text'):
            lines.append(f'#text({literal(block["text"])})\n\n')
    return '\n'.join(lines)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--blocks', required=True)
    parser.add_argument('--output', required=True)
    parser.add_argument('--typst', required=True)
    parser.add_argument('--progress-file')
    args = parser.parse_args()
    output = Path(args.output)
    output.mkdir(parents=True, exist_ok=True)
    baseline = json.loads(Path(args.blocks).read_text())
    edited = copy.deepcopy(baseline)
    editable = next((block for block in edited if block.get('text')), None)
    if editable is None:
        raise ValueError('No parsed real text to replace; refusing artificial filler')
    editable['text'] += '（本地可编辑性验证）'
    for name, blocks in [('baseline', baseline), ('edited', edited)]:
        source = output / f'{name}.typ'
        source.write_text(source_for(blocks, output))
        target = output / f'{name}.pdf'
        subprocess.run([args.typst, 'compile', '--root', str(ROOT), '--font-path',
                        '/System/Library/Fonts', str(source), str(target)], check=True, timeout=120)
        export_blocks(blocks, output / f'{name}-companion-flow.docx')
        progress(args.progress_file, f'COMPILED {name}')
    (output / 'provenance.json').write_text(json.dumps({'source_blocks': args.blocks,
        'pdf_engine': 'Typst', 'docx_engine': 'Zhijuan supplemental python-docx',
        'layout': 'flow mapping, original coordinates not reproduced',
        'original_exam_generation': False}, indent=2))


if __name__ == '__main__':
    main()
