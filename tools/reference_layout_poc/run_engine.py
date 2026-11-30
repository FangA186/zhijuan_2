"""Run one approved engine serially; heavy execution is explicitly invoked only."""
import argparse
import json
from pathlib import Path

from tools.reference_layout_poc.poc_execution import guarded, module, render_exports
from tools.reference_layout_poc.poc_paths import BUNDLED_PYTHON, PADDLE_PYTHON, POC, ROOT, sources


def input_set(engine):
    original = sources()
    word = POC / 'baseline/word-render' / (Path(original[0]['path']).stem + '.pdf')
    if engine == 'docling':
        word = ROOT / original[0]['path']
    inputs = [('word', word)]
    for index, item in enumerate(original[1:], 1):
        source = ROOT / item['path'] if engine == 'paddle' else POC / f'baseline/image-pdfs/image-{index}.pdf'
        inputs.append((f'image-{index}', source))
    for name, source in inputs:
        if not source.is_file():
            raise FileNotFoundError(source)
    return inputs


def execute_parser(engine, name, source, root, attempt, remedy=False):
    target = root / name / attempt
    progress = target / 'progress'
    target.mkdir(parents=True, exist_ok=True)
    output = target / 'output'
    if engine == 'paddle':
        command = module(PADDLE_PYTHON, 'paddle_trial', '--output', output,
                         '--progress-file', progress, *(['--no-unwarp'] if remedy else []), source)
        env = {}
    elif engine == 'docling':
        python = ROOT / '.runtime/four-library-poc/docling/venv/bin/python'
        command = module(python, 'docling_trial', '--output', output,
                         '--progress-file', progress, *(['--no-ocr'] if remedy else []), source)
        cache = ROOT / '.runtime/four-library-poc/docling/cache'
        env = {'HF_HOME': str(cache / 'huggingface'), 'XDG_CACHE_HOME': str(cache)}
    else:
        raise ValueError(engine)
    result = guarded(command, target / 'guard', progress, env)
    entry = {'input': name, 'source': str(source), 'attempt': attempt,
             'output': str(output), 'guard': result, 'remedy': remedy}
    documents = list(output.rglob('*.docx')) if output.exists() else []
    if documents:
        entry['exported_docx'] = [str(path) for path in documents]
        entry['editable_and_pdf_guard'] = render_exports(output, target / 'editable-renders')
    return entry


def run_parser(engine):
    root = POC / engine
    root.mkdir(parents=True, exist_ok=True)
    if (root / 'summary.json').exists():
        raise ValueError('Evidence exists; do not silently replay engine trials')
    reports = []
    remedied = False
    for name, source in input_set(engine):
        entry = execute_parser(engine, name, source, root, 'initial')
        reports.append(entry)
        failure = entry['guard']['reason'] != 'completed'
        if (engine == 'paddle' and failure and
                entry['guard']['reason'] in {'tree_rss_limit', 'system_available_floor', 'no_page_progress'} and
                entry['guard'].get('status') != 'NOT_STARTED' and not remedied):
            # One bounded diagnostic alternative per engine, never raise resource limits.
            remedied = True
            reports.append(execute_parser(engine, name, source, root, 'diagnostic-retry', True))
        (root / 'summary.json').write_text(json.dumps(reports, ensure_ascii=False, indent=2))
    return reports


def run_typst(binary):
    root = POC / 'typst'
    root.mkdir(parents=True, exist_ok=True)
    reports = []
    for name in ['word', 'image-1', 'image-2', 'image-3']:
        candidates = sorted((POC / 'docling' / name).glob('*/output/blocks.json'))
        if not candidates:
            reports.append({'input': name, 'status': 'NOT_RUN',
                            'reason': 'No actual parsed Docling blocks; no synthetic substitute'})
            continue
        blocks = candidates[-1]
        output = root / name / 'output'
        progress = root / name / 'progress'
        result = guarded(module(PADDLE_PYTHON, 'typst_trial', '--typst', binary,
            '--blocks', blocks, '--output', output, '--progress-file', progress),
            root / name / 'compile-guard', progress)
        entry = {'input': name, 'source_blocks': str(blocks), 'guard': result}
        if result['reason'] == 'completed':
            entry['word_companion_guard'] = render_exports(output, root / name / 'companion-renders')
            entry['pdf_pages_guard'] = guarded(module(BUNDLED_PYTHON, 'pdf_pages', output),
                                                root / name / 'pdf-pages-guard')
        reports.append(entry)
        (root / 'summary.json').write_text(json.dumps(reports, ensure_ascii=False, indent=2))
    (root / 'summary.json').write_text(json.dumps(reports, ensure_ascii=False, indent=2))
    return reports


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('engine', choices=['paddle', 'docling', 'typst'])
    parser.add_argument('--typst')
    args = parser.parse_args()
    previous = {'docling': 'paddle', 'typst': 'docling'}.get(args.engine)
    if previous and not (POC / previous / 'summary.json').exists():
        parser.error(f'Run {previous} first; trials are strictly serial')
    if args.engine == 'typst':
        if not args.typst:
            parser.error('--typst must name the installed verified executable')
        run_typst(args.typst)
    else:
        run_parser(args.engine)


if __name__ == '__main__':
    main()
