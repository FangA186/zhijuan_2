"""Offline probe: rebuild a student Word by in-place question replacement, no model or PDF.

Usage:
  .venv/bin/python tools/word_inplace_offline.py --source <original.docx> \
      --content <content.json> --spec <spec.json> [--scoring <scoring.json>] \
      [--proposal <proposal.json>] --out <directory>
"""
import argparse
import json
import sys
from hashlib import sha256
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))


def audit_summary(plan):
    counts = {}
    for item in plan['coverage']:
        counts[item['action']] = counts.get(item['action'], 0) + 1
    return {'counts': plan['counts'], 'coverage': counts, 'unsupported': plan['unsupported'],
            'metadata': [{'field': field['field'], 'action': field['action'],
                          'source_text': field.get('source_text', '')[:60],
                          'value': (field.get('value') or '')[:80]}
                         for field in plan['metadata']['fields']],
            'questions': [{'section': section['node_id'],
                           'ranges': [{'node_id': question['node_id'],
                                       'first': question['block_ids'][0],
                                       'last': question['block_ids'][-1],
                                       'blocks': len(question['block_ids']),
                                       'owned': question['owned']}
                                      for question in section['questions']]}
                          for section in plan['sections']],
            'pending': plan.get('metadata', {}).get('pending', []),
            'page_fields': plan.get('page_fields', {}),
            'plan_hash': plan.get('plan_hash')}


def main(argv=None):
    parser = argparse.ArgumentParser()
    parser.add_argument('--source', required=True)
    parser.add_argument('--content', required=True)
    parser.add_argument('--spec', required=True)
    parser.add_argument('--scoring')
    parser.add_argument('--proposal')
    parser.add_argument('--out', required=True)
    parser.add_argument('--label', default='word-inplace')
    args = parser.parse_args(argv)
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    source = Path(args.source).read_bytes()
    content = json.loads(Path(args.content).read_text())
    spec = json.loads(Path(args.spec).read_text())
    scoring = json.loads(Path(args.scoring).read_text()) if args.scoring else None
    proposal = json.loads(Path(args.proposal).read_text()) if args.proposal else None
    from services.draft_first.word_inplace import InplaceUnsupported, build_inplace_word
    try:
        built = build_inplace_word(source, content, spec, scoring, {}, None, proposal=proposal)
    except InplaceUnsupported as exc:
        (out / f'{args.label}-unsupported.json').write_text(json.dumps(exc.reasons, ensure_ascii=False, indent=1))
        print(json.dumps({'status': 'UNSUPPORTED', 'reasons': exc.reasons}, ensure_ascii=False))
        return 2
    docx_path = out / f'{args.label}.docx'
    docx_path.write_bytes(built['docx'])
    audit = {'artifact': built['artifact'], 'quality': built['quality'],
             'audit': audit_summary(built['plan'])}
    (out / f'{args.label}-audit.json').write_text(json.dumps(audit, ensure_ascii=False, indent=1,
                                                             default=str))
    (out / f'{args.label}-plan.json').write_text(json.dumps(built['plan'], ensure_ascii=False,
                                                            indent=1, default=str))
    from docx import Document
    Document(docx_path)
    print(json.dumps({'status': built['quality']['status'],
                      'source_sha256': sha256(source).hexdigest(),
                      'output_sha256': built['artifact']['output_sha256'],
                      'bytes': len(built['docx']),
                      'questions': built['plan']['counts']['questions'],
                      'sections': built['plan']['counts']['sections'],
                      'warnings': built['quality']['warnings']}, ensure_ascii=False))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
