"""Local native DOCX probe; exports observed Docling items, never source fallbacks."""
import argparse
import importlib.metadata
import json
from pathlib import Path


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--source', required=True, type=Path)
    parser.add_argument('--output', required=True, type=Path)
    parser.add_argument('--progress-file', type=Path)
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=True)
    from docling.datamodel.base_models import InputFormat
    from docling.document_converter import DocumentConverter
    converter = DocumentConverter(allowed_formats=[InputFormat.DOCX])
    if args.progress_file:
        args.progress_file.write_text('converter_ready')
    result = converter.convert(args.source, raises_on_error=False)
    document = result.document
    document.save_as_json(args.output / 'native.json')
    document.save_as_markdown(args.output / 'native.md')
    items = []
    for index, (item, level) in enumerate(document.iterate_items()):
        row = {'native_id': item.self_ref, 'label': item.label.value, 'level': level,
               'provenance': [p.model_dump(mode='json') for p in item.prov]}
        if hasattr(item, 'text'):
            row.update(kind='text', text=item.text)
        elif hasattr(item, 'data') and hasattr(item.data, 'grid'):
            row.update(kind='table', rows=[[cell.text for cell in r] for r in item.data.grid],
                       table_data=item.data.model_dump(mode='json'))
        elif item.label.value == 'picture':
            image = item.get_image(document)
            row.update(kind='image', image_path=None)
            if image is not None:
                path = args.output / f'picture-{index}.png'
                image.save(path)
                row['image_path'] = str(path.resolve())
        else:
            row['kind'] = 'unsupported'
        items.append(row)
    (args.output / 'observed-items.json').write_text(json.dumps({
        'engine': 'docling', 'version': importlib.metadata.version('docling'),
        'native_status': str(result.status), 'errors': [str(e) for e in result.errors],
        'items': items, 'native_docx_page_count': len(document.pages),
        'native_sections_observed': False,
        'note': 'No source OOXML fallback injected; missing figures/provenance stay missing.'}, ensure_ascii=False, indent=2))
    if args.progress_file:
        args.progress_file.write_text('native_docx_export_complete')
    print('COMPLETE_NATIVE_DOCLING', len(items), flush=True)


if __name__ == '__main__':
    main()
