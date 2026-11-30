"""A lost final-review response must not lose a previously rendered repair."""
from copy import deepcopy
from hashlib import sha256
from types import SimpleNamespace
from unittest import TestCase
from unittest.mock import patch
from tests.test_draft_container_binding import sample
from tests.test_layout_visual_chain import Jobs, StrictDrafts, Runtime, PASS_PAYLOAD
from tests.test_layout_review_loop import EDIT
from services.draft_first.container_binding import compile_container_binding
from services.draft_first.layout_worker import run_layout_job


class CrashCheckpoint(TestCase):
    def test_unknown_final_review_retains_applied_candidate_for_reconciliation(self):
        raw,content,proposal=sample();compiled=compile_container_binding(raw,content,proposal)
        job={'job_id':'j','session_id':'s','job_kind':'draft_layout','status':'QUEUED','version':1,
             'input':{'content':content,'source':{'storage_key':'source','sha256':sha256(raw).hexdigest()}},
             'attempts':[],'usage':{},'repair_rounds':0}
        jobs=Jobs(job);drafts=StrictDrafts(jobs)
        output={'compiled':compiled,'previews':[{'storage_key':'before.docx'}],
                'quality':{'status':'PASS','issues':[]},'candidate_sha256':'a'*64,'review_pdf_bytes':{}}
        payload=deepcopy(PASS_PAYLOAD)
        payload.update(status='REVIEW',issues=[{'page':1,'message':'spacing'}],tool_edits=EDIT)
        runtime=Runtime(payload)
        original=runtime.run
        def run(*args):
            if runtime.calls:raise TimeoutError('synthetic final review disconnect')
            return original(*args)
        runtime.run=run
        def render(_job,_data,_source,sealed,_store):
            return {**output,'compiled':sealed,'candidate_sha256':'b'*64,
                    'previews':[{'storage_key':'after.docx'}]}
        with patch('services.draft_first.layout_worker.DraftRepository',return_value=drafts), \
             patch('services.draft_first.layout_worker.TemplateFileStore',return_value=SimpleNamespace(root=None,read=lambda _:raw)), \
             patch('services.draft_first.layout_worker._prepare_binding',return_value=compiled), \
             patch('services.draft_first.layout_worker._build_preview',return_value=deepcopy(output)), \
             patch('services.draft_first.layout_review_inputs._page_count',return_value=1), \
             patch('services.draft_first.layout_visual_review.build_vision_inputs',return_value=[]), \
             patch('services.draft_first.layout_review_loop.build_preview',side_effect=render):
            run_layout_job('j',repository=jobs,runtime=runtime)
        self.assertEqual(drafts.finished['status'],'RECONCILING')
        self.assertEqual(jobs.job['repair_rounds'],1)
        self.assertEqual(jobs.job['compiled_candidate']['visual_edits'],EDIT)
        self.assertEqual(drafts.finished['result']['candidate_sha256'],'b'*64)
        self.assertEqual(drafts.finished['result']['previews'][0]['storage_key'],'after.docx')
        self.assertEqual(len(jobs.job['render_history']),2)
        self.assertEqual(drafts.finished['result']['visual_review']['status'],'UNKNOWN')
