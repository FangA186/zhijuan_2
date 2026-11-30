"""Create/remove temporary local sessions for the scoring-grid desktop acceptance.

Local-only fixtures: each clone copies one existing session, then adds a PROPOSED
scoring operation so the apply flow can be exercised without touching the
teacher's pending proposal. Remove them with cleanup() when the run finishes.
"""
import json
import uuid
from pathlib import Path

import psycopg

PENDING_SESSION = '2e357637-4118-5615-88a9-f0777268d4d4'
PENDING_OPERATION = 'f2fce523-8b0b-4e08-8cb6-a881c8adc41d'
APPLIED_SESSION = '1c790b30-3ada-5f30-89aa-832de4976bea'


def dsn():
    env = Path(__file__).resolve().parents[2] / '.env'
    for line in env.read_text(encoding='utf-8').splitlines():
        if not line.startswith('DATABASE_URL='):
            continue
        pairs = dict(token.split('=', 1) for token in line.split('=', 1)[1].split())
        return (f"postgresql://{pairs['user']}:{pairs['password']}@{pairs['host']}:"
                f"{pairs['port']}/{pairs['dbname']}")
    raise SystemExit('DATABASE_URL 未配置')


def connect():
    return psycopg.connect(dsn())


def clone(conn, source, pending_plan=None, copy_operation=None):
    """Copy a session; optionally record a PROPOSED scoring operation."""
    cur = conn.cursor()
    sid, op = str(uuid.uuid4()), str(uuid.uuid4())
    cur.execute('INSERT INTO workbench_sessions(session_id,exam_id,title,version,snapshot,created_at,updated_at) '
                'SELECT %s,exam_id,title,version,snapshot,now(),now() FROM workbench_sessions WHERE session_id=%s',
                (sid, source))
    cur.execute('INSERT INTO draft_first_sessions(session_id,mode,spec,content_revision,scoring_revision,'
                'legacy_snapshot,created_at,updated_at,layout_revision,binding_revision) '
                'SELECT %s,mode,spec,content_revision,scoring_revision,legacy_snapshot,now(),now(),'
                'layout_revision,binding_revision FROM draft_first_sessions WHERE session_id=%s', (sid, source))
    for table in ('draft_first_content_revisions', 'draft_first_scoring_revisions'):
        cur.execute(f'INSERT INTO {table}(session_id,revision,'
                    + ('base_revision,document,content_hash,created_by' if 'content' in table
                       else 'content_revision,plan,plan_hash,created_by')
                    + f',created_at) SELECT %s,revision,'
                    + ('base_revision,document,content_hash,created_by' if 'content' in table
                       else 'content_revision,plan,plan_hash,created_by')
                    + f',now() FROM {table} WHERE session_id=%s', (sid, source))
    if copy_operation:
        cur.execute('INSERT INTO draft_first_operations(operation_id,session_id,intent,status,'
                    'base_content_revision,base_scoring_revision,request_hash,proposal,result,created_at,updated_at) '
                    'SELECT %s,%s,intent,status,base_content_revision,base_scoring_revision,request_hash,'
                    'proposal,result,now(),now() FROM draft_first_operations WHERE operation_id=%s',
                    (op, sid, copy_operation))
    if pending_plan is not None:
        cur.execute('INSERT INTO draft_first_operations(operation_id,session_id,intent,status,'
                    'base_content_revision,base_scoring_revision,request_hash,proposal,result,created_at,updated_at) '
                    "VALUES (%s,%s,'SCORING','PROPOSED',%s,0,%s,%s,null,now(),now())",
                    (op, sid, pending_plan['content_revision'], '0' * 64,
                     json.dumps(pending_plan, ensure_ascii=False)))
    conn.commit()
    return sid


def copy_pending_plan(conn, session):
    cur = conn.cursor()
    cur.execute("SELECT plan FROM draft_first_scoring_revisions WHERE session_id=%s ORDER BY revision DESC LIMIT 1",
                (session,))
    plan = cur.fetchone()[0]
    plan = json.loads(json.dumps(plan))
    plan.pop('calculation', None)
    plan['status'] = 'PROPOSED'
    return plan


def scoring_item(item_id, kind, owners, points, included=None, status='KNOWN'):
    return {'item_id': item_id, 'kind': kind, 'owner_node_ids': owners, 'points_x100': points,
            'contributes_to_maximum': kind != 'subtotal', 'included_in_item_id': included,
            'source_evidence': [], 'status': status}


def edge_plan():
    """Merged questions, bonus, unresolved and an independent item with no question number."""
    return {'schema_version': 1, 'revision': 1, 'content_revision': 2, 'status': 'PROPOSED',
            'target_total_score_x100': 10000, 'source_declared_total_score_x100': None,
            'items': [
                scoring_item('subtotal_sec1', 'subtotal', ['sec1'], 4700),
                scoring_item('q1', 'question', ['q1'], 600, 'subtotal_sec1'),
                scoring_item('q2', 'question', ['q2'], 200, 'subtotal_sec1'),
                scoring_item('q3_q4', 'question', ['q3', 'q4'], 600, 'subtotal_sec1'),
                scoring_item('q5', 'bonus', ['q5'], 200, 'subtotal_sec1'),
                scoring_item('q6', 'question', ['q6'], None, 'subtotal_sec1', 'UNRESOLVED'),
                scoring_item('writing', 'independent', ['q8_as'], 100),
            ]}


def ensure(conn, clone_id, source, pending_plan=None, copy_operation=None):
    """Reuse a retained clone when present, otherwise create it."""
    cur = conn.cursor()
    cur.execute('SELECT 1 FROM workbench_sessions WHERE session_id=%s', (clone_id,))
    if cur.fetchone():
        if pending_plan is not None:
            cur.execute("UPDATE draft_first_operations SET proposal=%s WHERE session_id=%s "
                        "AND intent='SCORING' AND status='PROPOSED'",
                        (json.dumps(pending_plan, ensure_ascii=False), clone_id))
            conn.commit()
        return clone_id, False
    return clone(conn, source, pending_plan, copy_operation), True


def label(conn, sessions, title='评分网格验收临时会话'):
    """Draft-first revisions are append-only, so fixtures are retained and labelled."""
    cur = conn.cursor()
    for sid in sessions:
        cur.execute('UPDATE workbench_sessions SET title=%s WHERE session_id=%s', (title, sid))
    conn.commit()
