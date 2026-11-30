"""Explicit lightweight native-DOCX probe profile; leaves global parser limits unchanged."""
import argparse
import os
from pathlib import Path
import shutil

from tools.reference_layout_poc.resource_guard import run_guard


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--engine', choices=['docling', 'mineru'], required=True)
    parser.add_argument('--source', required=True, type=Path)
    parser.add_argument('--python', required=True, type=Path)
    parser.add_argument('--output', required=True, type=Path)
    parser.add_argument('--guard-output', required=True, type=Path)
    args = parser.parse_args()
    if args.source.suffix.lower() != '.docx':
        raise ValueError('This approved light profile only accepts native DOCX, never scanned inputs')
    sandbox = shutil.which('sandbox-exec')
    if not sandbox:
        raise RuntimeError('Network-denying OS sandbox unavailable; do not run private input')
    root = Path(__file__).resolve().parents[2]
    os.environ.update({'HF_HUB_OFFLINE': '1', 'TRANSFORMERS_OFFLINE': '1',
        'OMP_NUM_THREADS': '1', 'OPENBLAS_NUM_THREADS': '1', 'VECLIB_MAXIMUM_THREADS': '1',
        'MINERU_HOME': str(root / '.runtime/four-library-poc/mineru/home'),
        'MINERU_CONFIG': str(root / '.runtime/four-library-poc/mineru/home/config.yaml')})
    progress = args.output.resolve().parent / (args.output.name + '-progress.txt')
    command = [sandbox, '-p', '(version 1)(allow default)(deny network*)',
               str(args.python.absolute()), str(Path(__file__).with_name(f'library_probe_{args.engine}.py')),
               '--source', str(args.source.resolve()), '--output', str(args.output.resolve()),
               '--progress-file', str(progress)]
    result = run_guard(command, args.guard_output, progress, rss_limit=1024**3,
                       available_floor=4*1024**3, idle_seconds=90)
    print(result['reason'], result.get('peak_rss'), result.get('seconds'))
    if result['reason'] != 'completed' or not result['release']['verified']:
        raise SystemExit(1)


if __name__ == '__main__':
    main()
