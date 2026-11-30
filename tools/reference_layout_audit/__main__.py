"""Read-only facts CLI. Run with the isolated MinerU environment (PDFium+pypdf)."""
import argparse
import json
from pathlib import Path

from .compare import compare
from .docx_facts import inventory as docx_inventory
from .pdf_facts import inventory as pdf_inventory


def layout_margins(docx):
    for section in docx['sections']:
        for child in section['children']:
            if child['tag'] == 'pgMar':
                return {name + '_pt': int(child['attrs'].get(name, '0')) / 20
                        for name in ['left', 'right', 'top', 'bottom']}
    return None


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--source-docx', required=True, type=Path)
    parser.add_argument('--source-pdf', type=Path)
    parser.add_argument('--source-body-stop', type=int, default=88)
    parser.add_argument('--source-page-limit', type=int, default=3)
    parser.add_argument('--target-docx', type=Path)
    parser.add_argument('--target-pdf', type=Path)
    parser.add_argument('--output', required=True, type=Path)
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=True)
    evidence = {'source_docx': docx_inventory(args.source_docx, args.source_body_stop)}
    if args.source_pdf:
        evidence['source_pdf'] = pdf_inventory(args.source_pdf, args.source_page_limit,
                                                layout_margins(evidence['source_docx']))
    if args.target_docx:
        evidence['target_docx'] = docx_inventory(args.target_docx)
    if args.target_pdf:
        evidence['target_pdf'] = pdf_inventory(args.target_pdf, layout=layout_margins(evidence.get('target_docx', evidence['source_docx'])))
    for name, data in evidence.items():
        (args.output / (name + '.json')).write_text(json.dumps(data, ensure_ascii=False, indent=2))
    if args.target_docx:
        result = compare(evidence['source_docx'], evidence['target_docx'],
                         evidence.get('source_pdf'), evidence.get('target_pdf'))
        (args.output / 'comparison.json').write_text(json.dumps(result, ensure_ascii=False, indent=2))
        print(json.dumps({'overall': result['overall'], 'score': None,
                          'hard_failure_candidates': result['hard_failure_candidates']}, ensure_ascii=False))
    else:
        print('SOURCE_FACTS_ONLY: target not supplied; no fidelity verdict.')


if __name__ == '__main__':
    main()
