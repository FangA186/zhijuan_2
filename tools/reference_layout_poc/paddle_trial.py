"""Run local PP-Structure parsing and its own editable DOCX export on real sources."""
import argparse
import faulthandler
import json
import time
from pathlib import Path


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--output', required=True)
    parser.add_argument('--progress-file')
    parser.add_argument('--no-unwarp', action='store_true')
    parser.add_argument('inputs', nargs='+')
    args = parser.parse_args()
    output = Path(args.output)
    output.mkdir(parents=True, exist_ok=True)
    faulthandler.dump_traceback_later(120, repeat=True)
    def mark(value):
        if args.progress_file:
            Path(args.progress_file).write_text(value)
    print('STAGE import_pipeline', flush=True)
    from paddleocr import PPStructureV3
    started = time.monotonic()
    print('STAGE loading_models', flush=True)
    pipeline = PPStructureV3(device='cpu', enable_mkldnn=False,
        use_doc_orientation_classify=True, use_doc_unwarping=not args.no_unwarp,
        use_textline_orientation=True, use_table_recognition=True,
        use_formula_recognition=False, use_chart_recognition=False,
        use_seal_recognition=False, cpu_threads=1)
    print('MODELS_READY', round(time.monotonic()-started, 1), flush=True)
    mark('MODELS_READY')
    reports = []
    for source in args.inputs:
        begin = time.monotonic()
        target = output / Path(source).stem
        target.mkdir(exist_ok=True)
        pages = 0
        for index, result in enumerate(pipeline.predict(source)):
            dest = target / f'page-{index+1}'
            dest.mkdir(exist_ok=True)
            result.save_to_json(str(dest))
            result.save_to_markdown(str(dest))
            result.save_to_img(str(dest))
            if not hasattr(result, 'save_to_word'):
                raise RuntimeError('Installed PaddleOCR result has no save_to_word')
            result.save_to_word(str(dest))
            assert list(dest.glob('*.docx')), 'Exporter produced no editable Word file'
            pages += 1
            mark(f'PAGE_DONE {Path(source).name} {pages}')
            print('PAGE_DONE', Path(source).name, pages, flush=True)
        assert pages, 'Zero parsed pages is not success'
        reports.append({'source': source, 'pages': pages,
            'seconds': round(time.monotonic()-begin, 2), 'status': 'EXPORTED_NOT_VISUALLY_ACCEPTED'})
        (output/'timings.json').write_text(json.dumps(reports,ensure_ascii=False,indent=2))
    print('DONE', flush=True)


if __name__ == '__main__':
    main()
