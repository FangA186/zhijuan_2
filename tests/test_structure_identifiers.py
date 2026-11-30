import copy
import unittest
from services.workbench.structure_identifiers import normalize_section_question_collisions
from services.workbench.structures import validate_structure
from tests.test_native_proposal_strict_schema import structure_payload


class StructureIdentifierTests(unittest.TestCase):
    def test_distinct_section_question_namespaces_can_be_qualified_without_changing_facts(self):
        source = structure_payload(None)
        question = source['sections'][0]['questions'][0]
        question.update(id='sec1', material_group_id='m1')
        source['material_groups'] = [{'id': 'm1', 'question_ids': ['sec1'], 'source_pages': [1]}]
        before = copy.deepcopy(source)
        result = normalize_section_question_collisions(source)
        validate_structure(result)
        self.assertEqual(source, before)
        q = result['sections'][0]['questions'][0]
        self.assertNotEqual(q['id'], 'sec1')
        self.assertEqual(result['material_groups'][0]['question_ids'], [q['id']])
        self.assertEqual({k:v for k,v in q.items() if k != 'id'}, {k:v for k,v in question.items() if k != 'id'})
        self.assertEqual(normalize_section_question_collisions(result), result)

    def test_ambiguous_repeated_questions_and_bound_native_ids_remain_untouched(self):
        source = structure_payload(None)
        questions = source['sections'][0]['questions']
        questions.append(copy.deepcopy(questions[0]))
        self.assertEqual(normalize_section_question_collisions(source), source)
        with self.assertRaisesRegex(ValueError, 'ID 重复'):
            validate_structure(source)
        source = structure_payload({'bindings': []})
        source['sections'][0]['questions'][0]['id'] = 'sec1'
        self.assertEqual(normalize_section_question_collisions(source), source)


if __name__ == '__main__': unittest.main()
