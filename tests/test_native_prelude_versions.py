"""New metadata recognition fixes future bindings without invalidating frozen v1 jobs."""
from io import BytesIO
import copy
import unittest
from docx import Document
from services.workbench.native_prelude_context import compile_prelude_context,prelude_identity


class PreludeVersionTests(unittest.TestCase):
    def setUp(self):
        doc=Document();doc.add_paragraph('（全卷两个大题，共2个小题；满分100分，考试用时75分钟）')
        out=BytesIO();doc.save(out);self.source=out.getvalue()
        self.structure={'sections':[{'id':'s1','title':'一、选择题'},{'id':'s2','title':'二、综合题'}]}
        self.old=[{'paragraph_id':'xml-p1','action':'replace','selectors':['q1/prompt/0'],'images':{}}]

    def test_new_bindings_cannot_assign_exam_metadata_to_question_content(self):
        with self.assertRaisesRegex(ValueError,'CONTEXT_BINDING_REQUIRED'):
            compile_prelude_context(self.source,self.structure,self.old,required=True)
        new=copy.deepcopy(self.old);new[0]['selectors']=['context/full_exam_metrics']
        proof=compile_prelude_context(self.source,self.structure,new,required=True)
        self.assertEqual(proof['validator'],'native-prelude-context.v3')
        self.assertEqual(len(proof['parts']),1)

    def test_old_proof_keeps_its_identity_and_cannot_claim_the_new_version(self):
        proof=compile_prelude_context(self.source,self.structure,self.old,required=True,recognition_version=1)
        record={'prelude_context':proof,'manifest':{'entries':self.old},'source_normalization':{'existing':True}}
        self.assertIn('prelude_context_digest',prelude_identity(self.source,self.structure,record))
        record['prelude_context']['validator']='native-prelude-context.v2'
        with self.assertRaisesRegex(ValueError,'CONTEXT_BINDING_REQUIRED'):
            prelude_identity(self.source,self.structure,record)

    def test_unknown_recognizer_version_is_not_accepted(self):
        with self.assertRaisesRegex(ValueError,'VERSION_UNSUPPORTED'):
            compile_prelude_context(self.source,self.structure,self.old,recognition_version=99)
