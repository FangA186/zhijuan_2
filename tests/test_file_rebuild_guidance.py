import unittest
from unittest.mock import patch
from services.workbench.guidance import derive_session_guidance


class FileRebuildGuidanceTests(unittest.TestCase):
    def test_public_workflow_can_omit_private_failure_details_without_mislabeling_recovery(self):
        data={'state':{'structure':{'sections':[]},'workflow':{'stage':'failed','failed_stage':'rendering'}},'files':[]}
        with patch('services.workbench.guidance.project_structure',return_value=({},[])),patch('services.workbench.guidance.known_facts',return_value={}):
            result=derive_session_guidance(data,{}, {'status':'COMPLETED'}, {'stage':'failed'})
        self.assertEqual(result['status_label'],'待重建文件')
        self.assertEqual(result['stage'],'ready_for_input')
