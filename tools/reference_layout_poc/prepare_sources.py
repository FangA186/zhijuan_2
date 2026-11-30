"""Build current same-source rendering and pixel-preserving image PDF wrappers."""
import json
import os
from pathlib import Path

from tools.reference_layout_poc.docx_evidence import inspect
from tools.reference_layout_poc.poc_paths import BUNDLED_PYTHON, POC, RENDERER, ROOT, render_env, sources
from tools.reference_layout_poc.resource_guard import run_guard


def main():
    items = sources()
    baseline = POC / 'baseline'
    baseline.mkdir(parents=True, exist_ok=True)
    (baseline / 'input-manifest.json').write_text(json.dumps(items, ensure_ascii=False, indent=2))
    word = ROOT / items[0]['path']
    (baseline / 'word-ooxml.json').write_text(json.dumps(inspect(word), indent=2))
    os.environ.update(render_env())
    result = run_guard([str(BUNDLED_PYTHON), str(RENDERER), str(word),
                       '--output_dir', str(baseline / 'word-render'), '--emit_pdf', '--dpi', '110'],
                      baseline / 'word-render-guard')
    if result['reason'] != 'completed':
        raise RuntimeError(f'Word baseline render not completed: {result["reason"]}')
    from PIL import Image
    pages = []
    for index, item in enumerate(items[1:], 1):
        source = ROOT / item['path']
        with Image.open(source) as image:
            pages.append({'source': str(source), 'pixels': list(image.size), 'mode': image.mode})
    (baseline / 'image-dimensions.json').write_text(json.dumps(pages, ensure_ascii=False, indent=2))


if __name__ == '__main__':
    main()
