from unittest import TestCase
from services.workbench.structure_feedback import project_template_task


class RenderFeedback(TestCase):
    def test_known_local_render_failure_is_actionable_without_raw_logs(self):
        job={'job_id':'j','job_kind':'template_parse','status':'FAILED','stage':'failed',
             'error':'原件隔离预处理未能确认完整性；未调用模型：PDF字体映射数据缺失（Adobe CMap）；请修复服务器PDF渲染环境，原件无需重新上传'}
        task=project_template_task(job,'j')
        self.assertEqual(task['error_code'],'HERMES_PDF_RENDER_ENVIRONMENT')
        self.assertIn('无需重新上传',task['error'])
        job['error']='untrusted secret or user content'
        self.assertIsNone(project_template_task(job,'j')['error_code'])
