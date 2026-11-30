"""Validate evidence and bind independent AI verdicts; never infer source semantics."""
import json
from pathlib import Path
from jsonschema import Draft202012Validator
from .catalogue import digest

SCHEMA = json.loads((Path(__file__).resolve().parents[2] / 'contracts/requirements-review-v1.schema.json').read_text())


def validate_review(value, sources):
    if list(Draft202012Validator(SCHEMA).iter_errors(value)):
        raise ValueError('语义复核返回结构无效')
    source_map = {s['id']: s['text'] for s in sources}
    if len(value['source_ids']) != len(source_map) or set(value['source_ids']) != set(source_map):
        raise ValueError('语义复核未覆盖本次来源')
    if (value['status'] == 'PASS') != (not value['issues']):
        raise ValueError('语义复核结论与问题清单不一致')
    for issue in value['issues']:
        if issue['source_id'] not in source_map or issue['quote'] not in source_map[issue['source_id']]:
            raise ValueError('语义复核引用原文不存在')
    return value


def assert_reviewed(job):
    proposal = (job.get('result') or {}).get('proposal')
    expected = {s['id'] for s in job['input']['sources']}
    covered = set()
    for row in job.get('semantic_reviews', []):
        if row.get('candidate_hash') != digest(proposal) or row.get('input_hash') != job['input']['input_hash']:
            raise ValueError('语义复核版本已失效')
        sources = [s for s in job['input']['sources'] if s['id'] in row['verdict']['source_ids']]
        verdict = validate_review(row['verdict'], sources)
        if verdict['status'] != 'PASS': raise ValueError('AI语义复核尚未通过')
        covered.update(verdict['source_ids'])
    if covered != expected:
        raise ValueError('请先完成独立AI语义复核，不能直接确认')
