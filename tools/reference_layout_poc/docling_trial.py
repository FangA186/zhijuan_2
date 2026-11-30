"""Native Docling source parsing plus explicitly supplemental flow DOCX export."""
import argparse
import json
import time
from pathlib import Path

from tools.reference_layout_poc.flow_docx import export_blocks
from tools.reference_layout_poc.poc_paths import progress


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--output', required=True)
    parser.add_argument('--progress-file')
    parser.add_argument('--no-ocr', action='store_true')
    parser.add_argument('source')
    args = parser.parse_args()
    output = Path(args.output)
    output.mkdir(parents=True, exist_ok=True)
    print('STAGE importing_docling', flush=True)
    from docling.document_converter import DocumentConverter, PdfFormatOption
    from docling.datamodel.base_models import InputFormat
    from docling.datamodel.pipeline_options import PdfPipelineOptions
    options = PdfPipelineOptions()
    options.do_ocr = not args.no_ocr
    options.generate_picture_images = True
    options.images_scale = 1.0
    converter = DocumentConverter(format_options={InputFormat.PDF: PdfFormatOption(pipeline_options=options)})
    print('STAGE parsing_source', flush=True)
    started = time.monotonic()
    result = converter.convert(args.source, raises_on_error=False)
    status = str(result.status)
    (output / 'conversion-status.json').write_text(json.dumps({'status': status,
        'errors': [str(item) for item in result.errors], 'seconds': time.monotonic()-started}, indent=2))
    document = result.document
    document.save_as_json(output / 'document.json')
    document.save_as_markdown(output / 'document.md')
    blocks = []
    previous_page = None
    skipped_images = []
    for index, (item, level) in enumerate(document.iterate_items()):
        pages = [entry.page_no for entry in item.prov]
        page = pages[0] if pages else None
        if previous_page is not None and page is not None and page != previous_page:
            blocks.append({'kind': 'page_break'})
            progress(args.progress_file, f'PAGE_DONE {previous_page}')
        if page is not None:
            previous_page = page
        label = str(item.label)
        provenance = {'source_ref': item.self_ref, 'page': page, 'label': label}
        if hasattr(item, 'text'):
            blocks.append({'kind': 'text', 'text': item.text, **provenance})
        elif hasattr(item, 'data') and hasattr(item.data, 'grid'):
            rows = [[cell.text for cell in row] for row in item.data.grid]
            blocks.append({'kind': 'table', 'rows': rows, **provenance})
        elif label.endswith('picture') or 'PICTURE' in label:
            image = item.get_image(document)
            if image is None:
                skipped_images.append(provenance)
            else:
                path = output / f'picture-{index}.png'
                image.save(path)
                blocks.append({'kind': 'image', 'path': str(path.resolve()), **provenance})
    (output / 'blocks.json').write_text(json.dumps(blocks, ensure_ascii=False, indent=2))
    (output / 'export-scope.json').write_text(json.dumps({'exporter': 'Zhijuan supplemental python-docx flow',
        'layout_reconstructed': False, 'missing_picture_renders': skipped_images,
        'source': args.source, 'docling_status': status}, indent=2))
    if not any(block.get('text') or block.get('rows') for block in blocks):
        raise RuntimeError('Native parser returned no editable content')
    export_blocks(blocks, output / 'parsed-flow.docx')
    progress(args.progress_file, f'PAGE_DONE {previous_page}')
    print('DONE native_document_and_supplemental_flow_docx', flush=True)


if __name__ == '__main__':
    main()
