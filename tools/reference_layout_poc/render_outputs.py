"""Edit real exported DOCX files, reread them, then render both actual variants."""
import argparse
import json
import subprocess
import sys
from pathlib import Path

from tools.reference_layout_poc.docx_evidence import edit
from tools.reference_layout_poc.poc_paths import BUNDLED_PYTHON, RENDERER, progress, render_env


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--input-root', required=True)
    parser.add_argument('--output-root', required=True)
    parser.add_argument('--progress-file')
    args = parser.parse_args()
    root, output = Path(args.input_root), Path(args.output_root)
    files = sorted(root.rglob('*.docx'))
    if not files:
        raise RuntimeError('No actual DOCX exported; refusing synthetic substitute')
    output.mkdir(parents=True, exist_ok=True)
    reports = []
    for index, source in enumerate(files, 1):
        target = output / f'document-{index}'
        target.mkdir(exist_ok=True)
        changed = target / 'edited.docx'
        evidence = edit(source, changed)
        (target / 'edit-check.json').write_text(json.dumps(evidence, ensure_ascii=False, indent=2))
        for name, document in [('baseline', source), ('edited', changed)]:
            render = target / name
            command = [str(BUNDLED_PYTHON), str(RENDERER), str(document),
                       '--output_dir', str(render), '--emit_pdf', '--dpi', '110']
            with (target / f'{name}.log').open('wb') as log:
                result = subprocess.run(command, env=render_env(), stdout=log,
                                        stderr=subprocess.STDOUT, timeout=240)
            pdfs, images = list(render.glob('*.pdf')), list(render.glob('page-*.png'))
            if result.returncode or not pdfs or not images:
                raise RuntimeError(f'Actual {name} rendering failed: {source.name}')
            progress(args.progress_file, f'RENDER_DONE {index} {name}')
            evidence[name] = {'pdf': str(pdfs[0]), 'page_images': [str(p) for p in sorted(images)]}
        reports.append(evidence)
        (output / 'documents.json').write_text(json.dumps(reports, ensure_ascii=False, indent=2))
    print(json.dumps({'real_documents_edited_and_rendered': len(reports)}), flush=True)


if __name__ == '__main__':
    main()
