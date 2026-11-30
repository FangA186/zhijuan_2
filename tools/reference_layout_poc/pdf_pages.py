"""Render every real PDF page, retaining individual pages for visual review."""
import argparse
import json
from pathlib import Path

from pdf2image import convert_from_path
from pypdf import PdfReader
from tools.reference_layout_poc.poc_paths import RUNTIME


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('root')
    args = parser.parse_args()
    reports = []
    for source in sorted(Path(args.root).rglob('*.pdf')):
        target = source.with_suffix('')
        target.mkdir(exist_ok=True)
        pages = []
        count = len(PdfReader(source).pages)
        for index in range(count):
            path = target / f'page-{index+1}.png'
            image = convert_from_path(str(source), dpi=110, first_page=index+1,
                last_page=index+1, poppler_path=str(RUNTIME / 'bin/override'))[0]
            image.save(path)
            pages.append(str(path))
        reports.append({'pdf': str(source), 'pages': len(pages), 'images': pages})
    Path(args.root, 'pdf-pages.json').write_text(json.dumps(reports, indent=2))


if __name__ == '__main__':
    main()
