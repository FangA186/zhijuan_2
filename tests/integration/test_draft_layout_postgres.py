"""Isolated PostgreSQL lifecycle checks for layout adoption, history and versions."""
import json
from copy import deepcopy
from uuid import uuid4
from tests.integration import test_draft_first_postgres as base
from tests.test_draft_render import content
from tests.test_draft_container_binding import sample
from services.draft_first.container_binding import compile_container_binding
from services.draft_first.layout_profile import build_layout_preferences
from services.template_search.storage import TemplateFileStore


class DraftLayoutPostgresTests(base.DraftFirstPostgresTests):
    def test_new_ui_mode_is_atomic_and_existing_legacy_id_is_not_upgraded(self):
        key = 'new-draft-ui-' + uuid4().hex
        sid = self.workbench.create(key, draft_first=True)
        self.assertEqual(self.workbench.get(sid)['state']['workflow_mode'], 'draft_first_v1')
        self.assertIsNone(self.drafts.paper(sid)['content'])
        self.assertEqual(self.workbench.create(key, draft_first=True), sid)
        legacy_key = 'legacy-ui-' + uuid4().hex
        old = self.workbench.create(legacy_key)
        self.workbench.create(legacy_key, draft_first=True)
        self.assertNotIn('workflow_mode', self.workbench.get(old)['state'])
        with self.jobs.psycopg.connect(self.jobs.dsn) as conn:
            self.assertIsNone(conn.execute('SELECT 1 FROM draft_first_sessions WHERE session_id=%s', (old,)).fetchone())

    def completed_layout(self):
        self.drafts.complete_generation(self.jobs.get_by_job_id(self.generation_job_id),content(),
                                       {'target_total_score_x100':None,'deferred_issues':[]})
        current=self.drafts.paper(self.sid)['content']
        raw,_,proposal=sample();proposal['sections']=proposal['sections'][:1];proposal['sections'][0]['node_id']='s1'
        compiled=compile_container_binding(raw,current,proposal)
        source=TemplateFileStore().save('layout-isolated-'+self.sid,'source.docx',raw)
        preferences=build_layout_preferences({'template_id':'isolated'},docx_bytes=raw,source_refs={'template_id':'isolated'})
        identifier=str(uuid4())
        job={'job_id':identifier,'exam_id':'draft-layout:'+identifier,'job_kind':'draft_layout','status':'COMPLETED',
             'session_id':self.sid,'version':1,'created_at':'2026-11-02T00:00:00+00:00',
             'input':{'content':current,'source':source,'preferences':preferences},
             'result':{'compiled':compiled,'previews':[source],'candidate_sha256':source['sha256'],'quality':{'status':'PASS'},
                 'visual_review':{'status':'PASS','applied_repair_rounds':0,'issues':[],
                     'candidate_sha256':source['sha256'],'content_revision':current['revision'],
                     'usage':{'prompt_tokens':0,'completion_tokens':0,'total_tokens':0,'runs':0},
                     'can_continue':False,'blocked_reason':None}}}
        with self.jobs.psycopg.connect(self.jobs.dsn) as conn:self.drafts._insert_job(conn,job)
        return identifier

    def test_reference_adopt_confirm_export_restore_has_distinct_immutable_versions(self):
        job_id=self.completed_layout()
        with self.jobs.psycopg.connect(self.jobs.dsn) as conn:
            original=conn.execute('SELECT spec FROM draft_first_sessions WHERE session_id=%s',(self.sid,)).fetchone()[0]
        self.drafts.adopt_layout(self.sid,self.version(),'adopt',job_id)
        paper=self.drafts.paper(self.sid)
        self.assertEqual(paper['layout']['selected']['binding_revision'],1)
        self.assertEqual(paper['spec']['layout_preferences']['source'],'reference_major_layout_v1')
        confirmation=self.drafts.confirm(self.sid,self.version(),'confirm-layout',{
            'content_revision':1,'base_scoring_revision':0,'scoring_not_applicable':True,'dispositions':[]})
        job=self.drafts.admit_artifacts(self.sid,self.version(),'files-layout',{
            'confirmation_id':confirmation['confirmation_id'],'kinds':['student_docx']})
        frozen=self.jobs.get_by_job_id(job)['input']
        self.assertEqual(frozen['layout_binding']['binding_revision'],1)
        self.assertIsNotNone(frozen['layout_binding']['compiled'])
        with self.jobs.psycopg.connect(self.jobs.dsn) as conn:
            artifact=conn.execute('SELECT layout_revision,binding_revision,binding_hash FROM draft_first_artifacts WHERE job_id=%s',(job,)).fetchone()
            self.assertEqual(artifact[:2],(1,1));self.assertEqual(len(artifact[2]),64)
            conn.execute("UPDATE generation_jobs SET snapshot=jsonb_set(snapshot,'{status}','\"COMPLETED\"') WHERE exam_id=%s",('draft-first:'+job,))
        self.drafts.restore(self.sid,self.version(),1,'restore-layout')
        paper=self.drafts.paper(self.sid)
        self.assertEqual(paper['content']['revision'],2)
        self.assertEqual(paper['layout']['selected']['binding_revision'],2)
        self.assertFalse(paper['layout']['selected']['stale'])
        self.assertEqual(paper['confirmations'][0]['status'],'SUPERSEDED')
        self.assertEqual(paper['artifacts'][0]['status'],'STALE')
        with self.jobs.psycopg.connect(self.jobs.dsn) as conn:
            self.assertEqual(original,conn.execute('SELECT spec FROM draft_first_sessions WHERE session_id=%s',(self.sid,)).fetchone()[0])
        with self.assertRaises(Exception):
            with self.jobs.psycopg.connect(self.jobs.dsn) as conn:
                conn.execute("UPDATE draft_first_layout_bindings SET check_result='FAIL' WHERE session_id=%s",(self.sid,))

    def test_explicit_standard_selection_changes_only_layout_and_expires_confirmation(self):
        self.completed_layout()
        original=self.drafts.paper(self.sid)['content']
        self.drafts.select_standard_layout(self.sid,self.version(),'standard')
        paper=self.drafts.paper(self.sid)
        self.assertEqual(paper['content'],original)
        self.assertEqual(paper['spec']['layout_preferences']['layout_status'],'STANDARD_SELECTED')
        self.assertEqual(paper['layout']['selected']['strategy'],'standard_draft_v1')

    def test_edit_and_question_count_change_rebind_in_existing_section(self):
        from tests.draft_fixture import node
        job_id=self.completed_layout()
        self.drafts.adopt_layout(self.sid,self.version(),'adopt-edit',job_id)
        identifier=str(uuid4())
        self.drafts.admit_operation(self.sid,self.version(),identifier,{
            'operation_id':identifier,'intent':'MODIFY','base_content_revision':1,'base_scoring_revision':0,
            'target_node_ids':['s1','q1'],'instruction':'修改一句并新增题目','referenced_file_ids':[]})
        job=self._run_job(identifier)
        self.drafts.complete_operation(job,{'intent':'MODIFY','base_content_revision':1,'target_node_ids':['s1','q1'],
            'operations':[{'op':'replace_text','node_id':'q1','text':'修改后的题目保持原框架'},
                          {'op':'insert_node','node':node('new-question','question','s1',2,'新增题目')},
                          {'op':'insert_node','node':node('new-space','answer_space','new-question',0,'________')}]})
        self.drafts.apply_edit(self.sid,self.version(),identifier,'apply-with-layout')
        paper=self.drafts.paper(self.sid)
        self.assertEqual(paper['content']['revision'],2)
        self.assertEqual(paper['layout']['selected']['binding_revision'],2)
        self.assertFalse(paper['layout']['selected']['stale'])
        self.assertTrue(any(n['node_id']=='new-question' for n in paper['content']['nodes']))

    def test_late_artifact_cannot_restore_stale_download_or_overwrite_new_revision(self):
        job_id=self.completed_layout()
        self.drafts.adopt_layout(self.sid,self.version(),'adopt-late',job_id)
        artifact_id=self.drafts.admit_artifacts(self.sid,self.version(),'preview-late',{'confirmation_id':None,'kinds':['student_docx']})
        job=self.jobs.get_by_job_id(artifact_id)
        with self.jobs.psycopg.connect(self.jobs.dsn) as conn:
            conn.execute("UPDATE generation_jobs SET snapshot=jsonb_set(snapshot,'{status}','\"COMPLETED\"') WHERE exam_id=%s",(job['exam_id'],))
        self.drafts.restore(self.sid,self.version(),1,'restore-before-late')
        self.drafts.save_artifact(job,'student_docx',data=b'late',media='application/octet-stream')
        paper=self.drafts.paper(self.sid)
        self.assertEqual(paper['content']['revision'],2)
        self.assertEqual(paper['artifacts'][0]['status'],'STALE')
        self.assertIsNone(paper['artifacts'][0]['download_url'])
