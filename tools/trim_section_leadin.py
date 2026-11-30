"""List or apply one explicit section lead-in trim on the current draft (no model call).

Usage:
  .venv/bin/python tools/trim_section_leadin.py --session <sid> --list
  .venv/bin/python tools/trim_section_leadin.py --session <sid> --signature scope-20261118 \
      --drop sec1:2 --drop sec1:3 --reason '<why the named lines are not required>'
"""
import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))


def _collect(args, lines_by_section):
    drops = {}
    for item in args.drop:
        node_id, _, index = item.partition(':')
        if not node_id or not index.isdigit():
            raise SystemExit('格式应为 <section_id>:<1-based line>，例如 sec1:2')
        lines = lines_by_section.get(node_id)
        if not lines:
            raise SystemExit('未知章节：' + node_id)
        position = int(index)
        if not 1 <= position <= len(lines):
            raise SystemExit(f'{node_id} 只有 {len(lines)} 行，无法删除第 {position} 行')
        drops.setdefault(node_id, []).append(lines[position - 1])
    return drops


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--session', required=True)
    parser.add_argument('--list', action='store_true')
    parser.add_argument('--base-revision', type=int)
    parser.add_argument('--version', type=int, help='当前工作会话版本；缺省时由工具读取')
    parser.add_argument('--drop', action='append', default=[], metavar='SECTION:LINE')
    parser.add_argument('--reason', default='')
    parser.add_argument('--signature', default='manual')
    args = parser.parse_args()
    if not args.list and not args.drop:
        raise SystemExit('请加 --list 或 --drop <section>:<line>')
    from tools.local_runtime_config import load_dotenv
    load_dotenv()
    from services.draft_first.repository import DraftRepository
    from services.draft_first.scope_trim import ScopeTrimError, read_section_lines, trim_section_leadin
    repo = DraftRepository()
    with repo.psycopg.connect(repo.dsn) as conn:
        _, version, _ = repo._session(conn, args.session)
        spec, revision, _ = repo._draft(conn, args.session)
    sections = read_section_lines(repo, args.session, revision)
    if args.list:
        print(json.dumps({'session': args.session, 'version': version, 'revision': revision,
                          'sections': sections}, ensure_ascii=False, indent=1))
        return 0
    lines_by_section = {item['node_id']: item['lines'] for item in sections}
    drops = _collect(args, lines_by_section)
    if not args.reason.strip():
        raise SystemExit('必须用 --reason 记录为什么这些行属于非必要导语')
    try:
        result = trim_section_leadin(repo, args.session, expected_version=args.version or version,
                                     base_revision=args.base_revision or revision,
                                     drops=drops, reason=args.signature + ':' + args.reason)
    except (ScopeTrimError, ValueError) as exc:
        print(json.dumps({'error': type(exc).__name__, 'message': str(exc)}, ensure_ascii=False))
        return 1
    print(json.dumps({'result': result, 'version_before': version, 'revision_before': revision},
                     ensure_ascii=False, indent=1))
    return 0


if __name__ == '__main__':
    sys.exit(main())
