"""Different artifact bytes must never overwrite an older student's file identity."""
import unittest
from services.workbench.generated_file_identity import generated_file_identity,matches_generated_file
from tests.test_generated_native_draft_projection import fixture
from services.workbench.generated_file_projection import current_native_draft


class ImmutableFileTests(unittest.TestCase):
    def test_changed_content_has_distinct_id_and_same_content_is_idempotent(self):
        first=generated_file_identity('job','student','pdf',b'first')
        self.assertEqual(first,generated_file_identity('job','student','pdf',b'first'))
        self.assertNotEqual(first[0],generated_file_identity('job','student','pdf',b'second')[0])
        self.assertNotEqual(first[0],generated_file_identity('other','student','pdf',b'first')[0])

    def test_new_identity_must_match_current_report_hash(self):
        file,data,job=fixture();identifier,sha=generated_file_identity('job','student','pdf',b'new')
        file.update(id=identifier,content_sha256=sha)
        data['state']['workflow']['render_fit_report']['student_pdf_sha256']=sha
        self.assertTrue(current_native_draft(file,data,job))
        data['state']['workflow']['render_fit_report']['student_pdf_sha256']='0'*64
        self.assertFalse(current_native_draft(file,data,job))

    def test_forged_hash_cannot_reuse_legacy_identity(self):
        file,_,_=fixture();file['content_sha256']='a'*64
        self.assertFalse(matches_generated_file(file,'job','pdf','a'*64))
