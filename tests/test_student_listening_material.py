import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from tests.test_student_generation import StudentGenerationTests, PUBLIC
from services.exam.student_generation import generate_student


class ListeningMaterialTests(StudentGenerationTests):
    def test_listening_material_is_saved_privately_and_student_result_remains_public(self):
        script='A: Where is your school? B: It is next to the park. A: Thank you very much.'
        ctx, adapter, events=self.context([{'script':script},{'public':PUBLIC}])
        ctx.slot.update(source_kind='listening_fill_blank',slot_id='slot_001')
        with tempfile.TemporaryDirectory() as directory, patch('services.exam.listening_material.ROOT',Path(directory)):
            result=generate_student(ctx,(),(),None)
            files=list(Path(directory).glob('*.json'))
            self.assertEqual(len(files),1)
            self.assertIn(script,files[0].read_text())
            self.assertEqual(files[0].stat().st_mode & 0o777,0o600)
        self.assertEqual([r.role for r in adapter.calls],['listening_material','student_author'])
        self.assertEqual(set(result['candidate']),{'public'})
        self.assertNotIn(script,str(result['candidate']))
