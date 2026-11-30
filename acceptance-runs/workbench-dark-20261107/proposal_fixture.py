"""Seed a pending proposal only in the named isolated UI session. No jobs are scheduled."""
import hashlib
import json
import os
import sys
import uuid
from pathlib import Path

import psycopg
from services.draft_first.document import apply_proposal
from tools.local_runtime import load_dotenv

load_dotenv()
sid = json.loads(Path(__file__).with_name('test-session.json').read_text())['session_id']
with psycopg.connect(os.environ['DATABASE_URL']) as db:
    title, = db.execute('select title from workbench_sessions where session_id=%s', (sid,)).fetchone()
    assert title.startswith('UI验收专用')
    cr, sr = db.execute('select content_revision, scoring_revision from draft_first_sessions where session_id=%s', (sid,)).fetchone()
    intent = sys.argv[1]
    if intent == 'MODIFY':
        doc, = db.execute('select document from draft_first_content_revisions where session_id=%s and revision=%s', (sid,cr)).fetchone()
        node = next(n for n in doc['nodes'] if n['kind']=='question' and n['text'])
        proposal = dict(intent=intent, base_content_revision=cr, target_node_ids=[node['node_id']],
                        summary='验收用提案：补充审题提示', operations=[dict(op='replace_text',node_id=node['node_id'],
                        old_text=node['text'],text=node['text']+'（请仔细审题。）')])
        proposal['diff'] = apply_proposal(doc,proposal)['diff']
    else:
        assert intent == 'SCORING'
        proposal, = db.execute('select plan from draft_first_scoring_revisions where session_id=%s and revision=%s',(sid,sr)).fetchone()
        proposal.update(content_revision=cr,status='CUSTOMER_CONFIRMED')
    data = json.dumps(proposal,ensure_ascii=False)
    db.execute('insert into draft_first_operations (operation_id,session_id,intent,status,base_content_revision,base_scoring_revision,request_hash,proposal) values (%s,%s,%s,%s,%s,%s,%s,%s::jsonb)',
               (str(uuid.uuid4()),sid,intent,'PROPOSED',cr,sr,hashlib.sha256(data.encode()).hexdigest(),data))
    print(intent,cr,sr)
