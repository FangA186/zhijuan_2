"""Offline PostgreSQL temp-table and curriculum fixtures for batch manifest tests."""
from contextlib import contextmanager
from hashlib import sha256
from pathlib import Path
from types import SimpleNamespace
import json
import os
import psycopg
from psycopg import sql
from services.curriculum.selection import resolve_selection
from services.material_understanding.sources import epoch as mu_epoch
from tools.local_runtime import load_dotenv

TABLES = (
    'workbench_sessions',
    'workbench_messages',
    'workbench_files',
    'workbench_commands',
    'draft_first_sessions',
    'draft_first_content_revisions',
    'draft_first_scoring_revisions',
    'draft_first_confirmations',
    'draft_first_artifacts',
    'exam_template_document_sources',
    'generation_jobs',
    'generation_job_outbox',
)


def make_curriculum():
    materials = {
        'yw-4a': SimpleNamespace(
            id='yw-4a', title='四年级上册语文', is_visible=True, subject_name='语文',
            dims={'grade': '四年级', 'subject': '语文', 'term': '上册'},
        ),
    }
    tree = [
        {'id': 'u1', 'title': '第一单元', 'child_nodes': [
            {'id': 'u1_1', 'title': '观潮'}, {'id': 'u1_f', 'title': '复习'}]},
        {'id': 'u2', 'title': '第二单元', 'child_nodes': [
            {'id': 'u2_1', 'title': '呼风唤雨'}, {'id': 'u2_f', 'title': '复习'}]},
        {'id': 'u3', 'title': '第三单元', 'child_nodes': [{'id': 'u3_1', 'title': '古诗三首'}]},
        {'id': 'u4', 'title': '第四单元', 'child_nodes': [{'id': 'u4_1', 'title': '盘古开天地'}]},
        {'id': 'u5', 'title': '第五单元', 'child_nodes': [{'id': 'u5_1', 'title': '麻雀'}]},
    ]
    return SimpleNamespace(
        repo=SimpleNamespace(get_material_by_id=materials.get, get_chapter_tree=lambda _mid: tree),
    )


def open_temp_pg():
    load_dotenv()
    conn = psycopg.connect(os.environ['DATABASE_URL'])
    for name in TABLES:
        ident = sql.Identifier(name)
        conn.execute(sql.SQL('CREATE TEMP TABLE {} (LIKE public.{} INCLUDING ALL)').format(ident, ident))
    for sql_file in (
        'database/013_exam_batch_manifests.sql',
        'database/014_exam_batch_runs.sql',
        'database/015_exam_batch_reviews_and_exports.sql',
        'database/016_exam_paper_list_groups.sql',
    ):
        ddl = Path(sql_file).read_text(encoding='utf-8')
        ddl = ddl.replace('BEGIN;', '').replace('COMMIT;', '')
        ddl = ddl.replace('CREATE TABLE IF NOT EXISTS ', 'CREATE TEMP TABLE ')
        for fk in (
            'REFERENCES workbench_sessions(session_id) ON DELETE CASCADE',
            'REFERENCES exam_batch_manifests(manifest_id) ON DELETE CASCADE',
            'REFERENCES exam_batch_runs(run_id) ON DELETE CASCADE',
            'REFERENCES exam_batch_run_items(item_id) ON DELETE CASCADE',
        ):
            ddl = ddl.replace(fk, '')
        conn.execute(ddl)

    @contextmanager
    def connect(_dsn):
        yield conn

    jobs = SimpleNamespace(dsn='', psycopg=SimpleNamespace(connect=connect))
    return conn, jobs


def seed_session(conn, wb_repo, curriculum, *, units=('u1', 'u2', 'u3', 'u4'),
                 with_structure=False, suggestion=None):
    sid = wb_repo.create('batch-fixture', draft_first=True)
    selection = resolve_selection(
        [{'material_id': 'yw-4a', 'node_ids': list(units)}],
        repository=curriculum.repo,
    )
    row = conn.execute('SELECT snapshot FROM workbench_sessions WHERE session_id=%s', (sid,)).fetchone()
    state = dict(row[0])
    state['curriculum_selection'] = selection
    if with_structure:
        state['structure'] = {
            'template_id': None,
            'header': {'total_score_x100': 10000},
            'sections': [],
            'unresolved': [],
        }
    mu = {
        'id': 'mu-1',
        'status': 'COMPLETED',
        'values': {'title': '四年级语文单元测试', 'region': '上海市', 'duration_minutes': 90, 'purpose': 'practice'},
        'field_issues': [],
        'source_status': [],
    }
    if suggestion is not None:
        mu['multi_paper_suggestion'] = suggestion
    bundle = {'session_id': sid, 'state': state, 'files': [], 'messages': []}
    mu['input_epoch'] = mu_epoch(bundle)
    state['material_understanding'] = mu
    conn.execute('UPDATE workbench_sessions SET snapshot=%s::jsonb WHERE session_id=%s',
                 (json.dumps(state, ensure_ascii=False), sid))
    common = {
        'title': '四年级语文单元练习',
        'region': '上海市',
        'duration_minutes': 90,
        'purpose': 'practice',
        'difficulty_level': 'medium',
        'target_total_score_x100': 10000,
        'reference_question_policy': 'strict',
        'paper_delivery': {'mode': 'paper_only', 'answer_template_id': None, 'combined_reference_id': None},
        'material_id': 'yw-4a',
        'curriculum_selection_hash': selection['selection_hash'],
    }
    return sid, selection, common


def make_public_doc(stems: list[str], extra_nodes: list[dict] | None = None) -> dict:
    nodes = [
        {'node_id': f'q{i + 1}', 'kind': 'question', 'parent_id': 's1', 'order': i, 'number_label': str(i + 1), 'text': s}
        for i, s in enumerate(stems)
    ]
    return {'nodes': nodes + list(extra_nodes or [])}


def seed_doc_and_score(conn, sid: str, crev: int, doc: dict, srev: int = 1, plan: dict | None = None):
    conn.execute(
        'UPDATE draft_first_sessions SET content_revision=%s, scoring_revision=%s WHERE session_id=%s',
        (crev, srev, sid),
    )
    doc_raw = json.dumps(doc, ensure_ascii=False)
    conn.execute(
        'INSERT INTO draft_first_content_revisions(session_id, revision, document, content_hash, created_by) '
        'VALUES (%s,%s,%s::jsonb,%s,%s) '
        'ON CONFLICT (session_id, revision) DO UPDATE SET document=EXCLUDED.document, content_hash=EXCLUDED.content_hash',
        (sid, crev, doc_raw, sha256(doc_raw.encode()).hexdigest(), 'test'),
    )
    if plan is not None:
        plan_raw = json.dumps(plan, ensure_ascii=False)
        conn.execute(
            'INSERT INTO draft_first_scoring_revisions(session_id, revision, content_revision, plan, plan_hash, created_by) '
            'VALUES (%s,%s,%s,%s::jsonb,%s,%s) '
            'ON CONFLICT (session_id, revision) DO UPDATE SET plan=EXCLUDED.plan, plan_hash=EXCLUDED.plan_hash',
            (sid, srev, crev, plan_raw, sha256(plan_raw.encode()).hexdigest(), 'test'),
        )


def seed_confirmed_artifact(conn, store, sid: str, conf_id: str, crev: int, srev: int,
                            aid: str, kind: str, aud: str, payload: bytes):
    conn.execute(
        "INSERT INTO draft_first_confirmations(confirmation_id,session_id,content_revision,scoring_revision,"
        "requirements_revision,layout_version,review_snapshot,dispositions,status,scoring_not_applicable) "
        "VALUES (%s,%s,%s,%s,1,1,'[]'::jsonb,'[]'::jsonb,'CONFIRMED',false) "
        'ON CONFLICT (confirmation_id) DO NOTHING',
        (conf_id, sid, crev, srev),
    )
    key = f'test/{sid}/{aid}.bin'
    target = store.root / key
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_bytes(payload)
    conn.execute(
        "INSERT INTO draft_first_artifacts(artifact_id,session_id,job_id,kind,audience,status,content_revision,scoring_revision,"
        "confirmation_id,storage_key,byte_length,sha256) VALUES (%s,%s,%s,%s,%s,'READY',%s,%s,%s,%s,%s,%s)",
        (aid, sid, f'job-{aid}', kind, aud, crev, srev, conf_id, key, len(payload), sha256(payload).hexdigest()),
    )
