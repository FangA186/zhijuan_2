"""Pixel-preserving local JPEG-in-PDF wrappers for PDF-only parsers."""
import argparse
import hashlib
import json
from pathlib import Path

from PIL import Image
from pypdf import PdfReader
from reportlab.pdfgen import canvas


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--output', required=True)
    parser.add_argument('inputs', nargs='+')
    args = parser.parse_args()
    output = Path(args.output)
    output.mkdir(parents=True, exist_ok=True)
    reports = []
    for index, source in enumerate(map(Path, args.inputs), 1):
        raw = source.read_bytes()
        with Image.open(source) as image:
            width, height = image.size
        target = output / f'image-{index}.pdf'
        document = canvas.Canvas(str(target), pagesize=(width * 72/300, height * 72/300))
        document.drawImage(str(source), 0, 0, width=width * 72/300, height=height * 72/300)
        document.save()
        objects = PdfReader(target).pages[0]['/Resources']['/XObject']
        embedded = next(iter(objects.values())).get_object().get_data()
        if embedded != raw:
            raise AssertionError('Image wrapper recompressed the source pixels')
        reports.append({'source': str(source), 'pdf': str(target), 'source_sha256':
            hashlib.sha256(raw).hexdigest(), 'embedded_bytes_identical': True,
            'pixels': [width, height]})
    (output / 'wrappers.json').write_text(json.dumps(reports, ensure_ascii=False, indent=2))


if __name__ == '__main__':
    main()
