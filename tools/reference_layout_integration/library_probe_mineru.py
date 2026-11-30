"""Local MinerU DOCX Flash probe; no image model or cloud service enabled."""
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
    from mineru.parser import parse
    from mineru.parser.writer import FileBasedDataWriter
    if args.progress_file:
        args.progress_file.write_text('native_flash_parser_ready')
    result = parse(args.source, tier='flash', image_analysis=False)
    (args.output / 'native.json').write_text(result.to_json())
    (args.output / 'native.md').write_text(result.markdown())
    result.save(FileBasedDataWriter(str(args.output / 'assets-export')))
    (args.output / 'native-version.json').write_text(json.dumps({
        'engine': 'mineru', 'version': importlib.metadata.version('mineru'), 'tier': 'flash',
        'image_analysis': False, 'native_page_count': len(result.pages),
        'note': 'No raw OOXML fallback; true parser missing content remains missing.'}, indent=2))
    if args.progress_file:
        args.progress_file.write_text('native_flash_export_complete')
    print('COMPLETE_NATIVE_MINERU', len(result.pages), flush=True)


if __name__ == '__main__':
    main()
