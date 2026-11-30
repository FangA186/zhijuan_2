"""Exercise real proposal application in an outer transaction that always rolls back."""
import json
from contextlib import contextmanager
from types import SimpleNamespace
from uuid import uuid4
from tools.local_runtime import load_dotenv
load_dotenv()
from services.draft_first.repository import DraftRepository
from services.draft_first.document import apply_proposal
from services.workbench.repository import WorkbenchRepository

sid='8f7700f4-fed8-5a9e-8ef2-69eecbcc6e4a'
repo=DraftRepository()
before=WorkbenchRepository().get(sid)
psycopg=repo.psycopg
with psycopg.connect(repo.dsn) as connection:
    with connection.transaction(force_rollback=True):
        connection.execute("SET LOCAL lock_timeout='2s'")
        spec,revision,score_revision=repo._draft(connection,sid)
        original=repo._content(connection,sid,revision)
        original_score=repo._scoring(connection,sid,score_revision)
        identifier='format-tx-'+str(uuid4())
        proposal={'intent':'MODIFY','base_content_revision':revision,
                  'target_node_ids':[n['node_id'] for n in original['nodes']],
                  'operations':[{'op':'set_document_format','format':{'font_size_pt':13}}]}
        outcome=apply_proposal(original,proposal)
        proposal['diff']=outcome['diff']
        connection.execute('INSERT INTO draft_first_operations(operation_id,session_id,intent,status,'
                           'base_content_revision,base_scoring_revision,request_hash,proposal) '
                           "VALUES(%s,%s,'MODIFY','PROPOSED',%s,%s,%s,%s::jsonb)",
                           (identifier,sid,revision,score_revision,'a'*64,json.dumps(proposal)))
        @contextmanager
        def shared_connection(_):
            yield connection
        repo.psycopg=SimpleNamespace(connect=shared_connection)
        result=repo.apply_edit(sid,before['version'],identifier,identifier)
        assert result['content_revision']==revision+1
        updated=repo._content(connection,sid,revision+1)
        score=repo._scoring(connection,sid,score_revision+1)
        assert updated['format']['font_size_pt']==13
        assert score['content_revision']==revision+1
        assert score['items']==original_score['items']
        assert repo.paper(sid)['content']['format']['font_size_pt']==13
        print('PASS actual SQL apply, new content and scoring revisions, public format projection; outer rollback')
after=WorkbenchRepository().get(sid)
assert after['version']==before['version'] and after['state']==before['state']
print('PASS committed session unchanged')
