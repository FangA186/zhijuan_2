"""Batch 1-3 offline scenarios (S01-S06) for cross-disciplinary fault replay."""
from contextlib import contextmanager
from hashlib import sha256
from io import BytesIO
from pathlib import Path
import tempfile
from types import SimpleNamespace
from unittest.mock import Mock, patch
from zipfile import ZipFile

from lxml import etree as ET
from reference_code.adapter_contract import RunResult
from services.agent_runtime.dsh.terminal_failure import resolve_terminal_error, terminal_failure_code
from services.draft_first.layout_worker import run_layout_job
from services.draft_first.word_integrity import assert_ooxml_tree_integrity, preorder_node_ids
from services.draft_first.word_inplace.preview_v2 import preview_inplace_word
from services.material_understanding.recovery import isolated_parser_assist, normalize_understanding_payload
from services.workbench.control_reconcile import reconcile_interrupt
from tools.replay_fault_fixtures import (
    RecordingJobs, contains_private_leak, make_gen_job, make_node, make_paper,
    make_reconcile_service, run_worker_replay,
)


def s01_material_fallback():
    with tempfile.TemporaryDirectory() as tmp:
        good, bad = Path(tmp) / 'yuwen.pdf', Path(tmp) / 'broken.txt'
        good.write_bytes(b'%PDF-1.4')
        bad.write_bytes(b'corrupt')

        @contextmanager
        def reader(data, suffix, deadline):
            yield {'pages': [{'p': 1, 'text': '三年级语文第一单元'}]}, tmp

        ctx = isolated_parser_assist(
            {'sources': [{'source_id': 's1', 'kind': 'file'}, {'source_id': 's2', 'kind': 'file'}]},
            [str(good), str(bad)], read_document_fn=reader,
        )
        norm = normalize_understanding_payload({'status': 'PARTIAL', 'values': {'title': '三年级语文测验'},
            'source_status': [{'source_id': 's1', 'status': 'read', 'message': None},
                              {'source_id': 's2', 'status': 'unreadable', 'message': '格式不支持'}]})
        ok = ctx['parser_assistance'][1]['status'] == 'unreadable' and 'parsed' in ctx['parser_assistance'][0] and norm['status'] == 'PARTIAL'
        return ok, False, False, contains_private_leak(norm), '可读PDF保留，损坏TXT局部隔离'


def s02_word_pdf_decoupling():
    from tests.test_draft_container_binding import sample
    raw, content, _ = sample()
    word_bytes = b'PK\x03\x04word-ok'
    asset = {'media_type': 'application/vnd.openxmlformats-officedocument.wordprocessingml.document',
             'storage_key': 'k-word', 'sha256': sha256(word_bytes).hexdigest()}
    store = SimpleNamespace(read=lambda _: raw, save=lambda d, n, b: asset)
    job = {'job_id': 'j-hist', 'session_id': 'sid-hist', 'job_kind': 'draft_layout', 'version': 1, 'status': 'QUEUED',
           'attempts': [], 'input': {'source': {'storage_key': 'src', 'sha256': sha256(raw).hexdigest()},
           'content': content, 'spec': {'title': '八年级历史期中'}, 'assets': {}, 'canonical_student_word': True, 'format': 'word_pdf'}}
    jobs = RecordingJobs(job)

    class _Drafts:
        def __init__(self, repo):
            self.repo = repo

        def finish_layout(self, j, status, err, result=None):
            self.repo.replace({**j, 'status': status, 'error': err, 'result': result}, j['version'])

    with patch('services.draft_first.layout_worker.DraftRepository', _Drafts), \
         patch('services.draft_first.layout_worker.TemplateFileStore', return_value=store), \
         patch('services.draft_first.canonical_student_word.render_student_word', return_value=word_bytes), \
         patch('services.draft_first.template_quality.source_reference_pdf', return_value=b'%PDF-1.4\n%%EOF'), \
         patch('services.draft_first.docx_helpers.pdf_from_docx', side_effect=OSError('soffice timeout')):
        run_layout_job('j-hist', repository=jobs, runtime=SimpleNamespace())
    res = jobs.job.get('result') or {}
    previews = res.get('previews') or [{}]
    ok = jobs.job['status'] == 'FAILED' and previews[0].get('storage_key') == 'k-word' and bool(res.get('word_ready')) and not res.get('pdf_ready')
    return ok, False, False, contains_private_leak(jobs.job), 'PDF失败仅阻断word_pdf定稿，Word预览资产保留'


def s03_reconciling_unlock():
    job = {'job_id': 'j-geo', 'session_id': 'sid-geo', 'job_kind': 'draft_generation', 'status': 'RECONCILING',
           'version': 1, 'active_request': {'task_ref': 'j-geo:draft:1'}, 'deadline_utc': '2000-01-01T00:00:00+00:00'}
    state = {'task': {'id': 'j-geo', 'kind': 'draft_generation', 'status': 'RECONCILING', 'stage': 'reconciling'},
             'draft_first': {'status': 'RECONCILING', 'job_id': 'j-geo', 'job_status': 'RECONCILING', 'content_revision': 0}}
    service, db = make_reconcile_service('sid-geo', state, job)
    adapter = Mock()
    adapter.get_terminal.return_value = {'run_id': 'j-geo:draft:1', 'status': 'failed', 'usage': {'total_tokens': 10}}
    reconcile_interrupt('sid-geo', control=service, adapter=adapter)
    settled = db['jobs']['j-geo']
    ok = adapter.get_terminal.call_count == 1 and settled['status'] == 'FAILED'
    return ok, settled['status'] == 'RECONCILING', adapter.get_terminal.call_count != 1, False, 'GET核对终态解锁，0重放'


def s04_word_4d_integrity():
    from tests.test_batch2_word_claims_integrity import _bookmark_ids, _source_with_questions
    from tests.test_word_preview_v2_roles import _spec
    nodes = [make_node('s1', 'section', None, 0, '一、听力与阅读')]
    for i in range(1, 5):
        qid = f'q{i}'
        nodes.extend([make_node(qid, 'question', 's1', i - 1, f'Question {i}', number_label=str(i)),
                      make_node(f'{qid}_o1', 'option', qid, 0, 'A. One\nB. Two', number_label='A'),
                      make_node(f'{qid}_as', 'answer_space', qid, 1, 'Answer: ____')])
    content = make_paper('小学五年级英语单元评估', nodes)
    spec = {**_spec(), 'title': content['title'], 'subject': '英语', 'grade': '五年级'}
    out = preview_inplace_word(_source_with_questions(4), content, spec)
    with ZipFile(BytesIO(out['docx'])) as pkg:
        root = ET.fromstring(pkg.read('word/document.xml'))
    assert_ooxml_tree_integrity(root, content)
    marks, expected = _bookmark_ids(root, content), preorder_node_ids(content)
    return marks == expected, False, False, contains_private_leak(content), f'4D树与前序书签完整({len(marks)}节点)'


def s05_partial_degradation():
    nodes = [make_node('s1', 'section', None, 0, '一、解答题', source_refs=['reference-section:s1']),
             make_node('q1', 'question', 's1', 0, '求函数 f(x)=x^2 在 x=1 处的导数。',
                       number_label='1', source_refs=['reference-question:q1'])]
    cand = {'paper': make_paper('高二数学月考', nodes), 'scoring_intent': {'target_total_score_x100': 1000, 'deferred_issues': []}}
    fail = RunResult(status='SUCCEEDED', payload=cand, provider_request_ids=(), usage={'prompt_tokens': 100, 'completion_tokens': 20}, error_code=None)
    contract = [{'ref': 'reference-section:s1', 'title': '一、解答题', 'instructions': '', 'questions': [
        {'ref': 'reference-question:q1', 'number_label': '1', 'kind': 'short_answer', 'response_format': 'short_answer', 'material_group_id': None},
        {'ref': 'reference-question:q2', 'number_label': '2', 'kind': 'short_answer', 'response_format': 'short_answer', 'material_group_id': None},
    ]}]
    job, drafts, calls = run_worker_replay(make_gen_job('j-math', '高二数学月考', contract=contract), [fail, fail])
    ok = job['status'] == 'SUCCEEDED' and drafts.saved_paper['status'] == 'PARTIAL' and len(calls) == 2
    return ok, False, len(calls) > 2, contains_private_leak(drafts.saved_paper), '重复缺题触发Tier 3 PARTIAL保底'


def s06_gateway_error_split():
    c_auth = terminal_failure_code('error', {'error': {'status': 403, 'message': 'invalid api key'}})
    c_budget = terminal_failure_code('error', {'error': {'status': 403, 'message': 'insufficient balance'}})
    c_proxy = resolve_terminal_error(
        'error', SimpleNamespace(terminal_error_code='DSH_PROVIDER_AUTH_FAILED'),
        SimpleNamespace(provider_proxy=SimpleNamespace(diagnostics=[{'stage': 'local_auth', 'status': 403}])),
    )
    ok = (c_auth == 'DSH_PROVIDER_AUTH_FAILED' and c_budget == 'DSH_PROVIDER_BALANCE_INSUFFICIENT'
          and c_proxy == 'DSH_LOCAL_PROXY_AUTH_FAILED')
    return ok, False, False, False, f'auth={c_auth}, balance={c_budget}, proxy={c_proxy}'
