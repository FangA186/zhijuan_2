import unittest
from services.requirements.progress import progress
from services.workbench.guidance import derive_session_guidance
from tests.requirements_fixture import fixture


class ProgressTests(unittest.TestCase):
    def test_public_progress_has_real_counts_and_safe_phase(self):
        job={'created_at':'2026-10-30T10:00:00Z','updated_at':'2026-10-30T10:02:00Z',
             'input':{'sources':[{}, {}, {}]},'chunks':[{}],
             'active_request':{'role':'requirements_interpreter','payload':{'phase':'extract_requirement_chunk','secret':'private'}}}
        p=progress(job)
        self.assertEqual((p['phase'],p['completed_blocks'],p['total_blocks']),('reading',1,3))
        self.assertNotIn('secret',str(p))
        for role,expected in [('requirements_reviewer','reviewing'),('planner_repair','repairing')]:
            job['active_request']['role']=role
            self.assertEqual(progress(job)['phase'],expected)

    def test_requirement_job_is_never_labelled_as_paper_generation(self):
        data={'state':{'structure':fixture()[2]},'files':[]}
        for status,label in [('RUNNING','尚未出题'),('FAILED','需求理解失败'),('RECONCILING','待核对'),('PAUSED','已暂停')]:
            g=derive_session_guidance(data,None,{'status':status,'stage':'requirements'},{'stage':'specification'})
            self.assertIn(label,g['status_label'])
            self.assertNotIn('试卷生成中',g['status_label'])
