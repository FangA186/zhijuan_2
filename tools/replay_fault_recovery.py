"""Cross-disciplinary 10-scenario offline fault recovery replay runner."""
from __future__ import annotations

import argparse
from io import BytesIO
import json
from pathlib import Path
import sys
from unittest.mock import patch
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from lxml import etree as ET
from reference_code.adapter_contract import RunResult
from services.draft_first.validation import node_hashes
from services.draft_first.word_integrity import W_NS, assert_ooxml_tree_integrity, preorder_node_ids
from services.draft_first.word_inplace.preview_v2 import preview_inplace_word
from tools.replay_fault_fixtures import (
    contains_private_leak, make_gen_job, make_node, make_paper,
    nonstandard_music_template, run_worker_replay,
)
from tools.replay_fault_scenarios_b13 import (
    s01_material_fallback, s02_word_pdf_decoupling, s03_reconciling_unlock,
    s04_word_4d_integrity, s05_partial_degradation, s06_gateway_error_split,
)


def _choice_question_contract(qids=('q1', 'q2', 'q3')):
    return [{'ref': 'reference-section:s1', 'title': '一、选择题', 'instructions': '', 'questions': [
        {'ref': f'reference-question:{q}', 'number_label': str(i + 1), 'kind': 'single_choice',
         'response_format': 'standalone_choice', 'material_group_id': None}
        for i, q in enumerate(qids)
    ]}]


def _s07_node_patch_self_heal():
    nodes = [
        make_node('s1', 'section', None, 0, '一、选择题', source_refs=['reference-section:s1']),
        make_node('q1', 'question', 's1', 0, '下列变化属于化学变化的是（ ）', number_label='1', source_refs=['reference-question:q1']),
        make_node('q1_a', 'option', 'q1', 0, '冰融化', number_label='A'),
        make_node('q1_b', 'option', 'q1', 1, '铁生锈', number_label='B'),
        make_node('q2', 'question', 's1', 1, '下列物质中属于纯净物的是（ ）。', number_label='2', source_refs=['reference-question:q2']),
        make_node('q3', 'question', 's1', 2, '氧气的化学式是（ ）。', number_label='3', source_refs=['reference-question:q3']),
        make_node('q3_a', 'option', 'q3', 0, 'O2', number_label='A'),
        make_node('q3_b', 'option', 'q3', 1, 'CO2', number_label='B'),
    ]
    bad_cand = {'paper': make_paper('九年级化学练习', nodes), 'scoring_intent': {'target_total_score_x100': 600, 'deferred_issues': []}}
    r1 = RunResult(status='SUCCEEDED', payload=bad_cand, provider_request_ids=(),
                   usage={'prompt_tokens': 500, 'cacheReadTokens': 400, 'completion_tokens': 50}, error_code=None)
    ops = [{'op': 'insert_node', 'node': make_node('q2_a', 'option', 'q2', 0, '蒸馏水', number_label='A')},
           {'op': 'insert_node', 'node': make_node('q2_b', 'option', 'q2', 1, '空气', number_label='B')}]
    r2 = RunResult(status='SUCCEEDED', payload={'summary': '补全第2题选项', 'operations': ops},
                   provider_request_ids=(), usage={'prompt_tokens': 120, 'completion_tokens': 30}, error_code=None)
    before_h = node_hashes(bad_cand['paper'])
    job, drafts, calls = run_worker_replay(make_gen_job('j-chem', '九年级化学练习', contract=_choice_question_contract()), [r1, r2])
    after_h = node_hashes(drafts.saved_paper)
    slice_ids = {n['node_id'] for n in calls[1]['payload']['document']['nodes']}
    unchanged = all(after_h[k] == before_h[k] for k in ('s1', 'q1', 'q1_a', 'q1_b', 'q3', 'q3_a', 'q3_b'))
    ok = (job['status'] == 'SUCCEEDED' and drafts.saved_paper['status'] == 'EDITABLE_DRAFT'
          and calls[1]['role'] == 'paper_editor' and 'q1' not in slice_ids and 'q3' not in slice_ids and unchanged)
    return ok, False, len(calls) != 2, contains_private_leak(drafts.saved_paper), '最小切片单题自愈，非目标hash 100%不变'


def _s08_node_patch_reject_tamper_to_partial():
    nodes = [make_node('s1', 'section', None, 0, '一、非选择题'),
             make_node('q1', 'question', 's1', 0, '简述细胞呼吸的场所。', number_label='1'),
             make_node('q2', 'question', 's1', 1, '如图所示为叶绿体结构，写出字母名称。', number_label='2')]
    bad_cand = {'paper': make_paper('高一生物单元测验', nodes), 'scoring_intent': {'target_total_score_x100': 1000, 'deferred_issues': []}}
    r1 = RunResult(status='SUCCEEDED', payload=bad_cand, provider_request_ids=(), usage={'prompt_tokens': 300, 'completion_tokens': 40}, error_code=None)
    tamper = {'summary': '越界篡改q1', 'operations': [{'op': 'replace_text', 'node_id': 'q1', 'text': '已篡改q1'}]}
    r2 = RunResult(status='SUCCEEDED', payload=tamper, provider_request_ids=(), usage={'prompt_tokens': 80, 'completion_tokens': 20}, error_code=None)
    job, drafts, calls = run_worker_replay(make_gen_job('j-bio', '高一生物单元测验'), [r1, r2])
    q1_text = next(n['text'] for n in drafts.saved_paper['nodes'] if n['node_id'] == 'q1')
    ok = job['status'] == 'SUCCEEDED' and drafts.saved_paper['status'] == 'PARTIAL' and q1_text == '简述细胞呼吸的场所。' and len(calls) == 2
    return ok, False, len(calls) != 2, contains_private_leak(drafts.saved_paper), '拦截越界补丁并0重试降级PARTIAL'


def _s09_privacy_redline_blocks_patch_and_partial():
    nodes = [make_node('s1', 'section', None, 0, '一、阅读'),
             make_node('q1', 'question', 's1', 0, '请赏析作者情感。\n参考答案：表达了思乡之情。', number_label='1')]
    leak_cand = {'paper': make_paper('八年级语文测验', nodes), 'scoring_intent': {'target_total_score_x100': 500, 'deferred_issues': []}}
    r1 = RunResult(status='SUCCEEDED', payload=leak_cand, provider_request_ids=(), usage={'prompt_tokens': 100, 'completion_tokens': 10}, error_code=None)
    job, drafts, calls = run_worker_replay(make_gen_job('j-priv', '八年级语文测验'), [r1, r1])
    ok = job['status'] == 'PAUSED' and drafts.saved_paper is None and len(calls) == 2
    return ok, False, len(calls) != 2, False, '私密答案泄漏红线阻断补丁与PARTIAL降级'


def _s10_nonstandard_word_ai_slot_fallback():
    source, content, spec = nonstandard_music_template()
    rejected = False
    try:
        preview_inplace_word(source, content, spec)
    except ValueError:
        rejected = True
    mapper = lambda p: {'header_end_index': 3, 'frame_start_index': 8, 'heading_indices': [3], 'question_start_indices': [4, 6]}
    with patch.dict('os.environ', {'ZHIJUAN_AI_SLOT_FALLBACK': '1'}):
        out = preview_inplace_word(source, content, spec, slot_mapper=mapper)
    with ZipFile(BytesIO(out['docx'])) as pkg:
        root = ET.fromstring(pkg.read('word/document.xml'))
    assert_ooxml_tree_integrity(root, content)
    ok = rejected and len(root.xpath('.//w:bookmarkStart', namespaces=W_NS)) == len(preorder_node_ids(content))
    return ok, False, False, contains_private_leak(content), '默认关闭开关保底拦截；开启后通过AI槽位识别与4D验收'


SCENARIOS = [
    ('S01', '小学语文', 'Batch1', '多文件局部隔离容错', s01_material_fallback),
    ('S02', '初中历史', 'Batch1', 'Word/PDF独立交付解耦', s02_word_pdf_decoupling),
    ('S03', '初中地理', 'Batch1', 'RECONCILING只读核对解锁', s03_reconciling_unlock),
    ('S04', '小学英语', 'Batch2', '70+与嵌套节点4D树完整', s04_word_4d_integrity),
    ('S05', '高中数学', 'Batch3', '有限修复降级PARTIAL', s05_partial_degradation),
    ('S06', '高中物理', 'Batch3', '403与余额不足诊断拆解', s06_gateway_error_split),
    ('S07', '初中化学', 'Batch4', '受控单题node_patch自愈', _s07_node_patch_self_heal),
    ('S08', '高中生物', 'Batch4', 'node_patch越界拒收降级', _s08_node_patch_reject_tamper_to_partial),
    ('S09', '初中语文', 'Batch4', '隐私红线阻断降级与补丁', _s09_privacy_redline_blocks_patch_and_partial),
    ('S10', '小学音乐', 'Batch4', '非标准Word AI槽位映射兜底', _s10_nonstandard_word_ai_slot_fallback),
]


def run_replay(out_dir=None):
    rows = []
    for sid, subject, batch, name, fn in SCENARIOS:
        passed, deadlock, auto_replay, leak, detail = fn()
        rows.append({'id': sid, 'grade_subject': subject, 'batch': batch, 'name': name,
                     'passed': bool(passed), 'deadlock': bool(deadlock),
                     'auto_replay': bool(auto_replay), 'private_leak': bool(leak), 'detail': detail})
    summary = {
        'total': len(rows), 'passed': sum(r['passed'] for r in rows), 'failed': sum(not r['passed'] for r in rows),
        'deadlocks': sum(r['deadlock'] for r in rows), 'auto_replays': sum(r['auto_replay'] for r in rows),
        'private_leaks': sum(r['private_leak'] for r in rows), 'model_calls_live': 0, 'scenarios': rows,
    }
    if out_dir:
        dest = Path(out_dir)
        dest.mkdir(parents=True, exist_ok=True)
        (dest / 'summary.json').write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding='utf-8')
    return summary


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--out-dir', default='')
    args = parser.parse_args()
    result = run_replay(out_dir=args.out_dir or None)
    print(json.dumps({k: v for k, v in result.items() if k != 'scenarios'}, ensure_ascii=False))
    raise SystemExit(0 if result['passed'] == result['total'] and not (result['deadlocks'] or result['auto_replays'] or result['private_leaks']) else 1)
