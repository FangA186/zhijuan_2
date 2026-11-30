import copy
import unittest
from services.requirements.validation import validate_proposal
from services.requirements.catalogue import resolve_scope
from services.requirements.sources import chunks
from services.requirements.budget import reserve_state, settle_state, BudgetUnavailable
from tests.requirements_fixture import fixture


class RequirementsValidationTests(unittest.TestCase):
    def test_selected_range_minus_exception_is_not_a_program_semantic_conflict(self):
        nodes = fixture()[0]
        scope = resolve_scope(nodes, {'base':'selected_nodes','include_node_ids':['u1','u2'], 'exclude_node_ids':['l2']})
        self.assertEqual(scope['topics'], ['课文1'])

    def test_exclusion_reference_is_not_treated_as_required_content(self):
        nodes, sources, raw, proposal = fixture()
        proposal['requirements'][0]['node_ids'] = ['u4']
        checked = validate_proposal(proposal, sources, nodes, raw, 200)
        self.assertEqual(checked['questions'], [])

    def test_ai_exclusion_is_computed_by_ids_not_regex(self):
        nodes, sources, raw, proposal = fixture()
        checked = validate_proposal(proposal, sources, nodes, raw, 200)
        self.assertEqual(checked['scope']['topics'], ['课文1', '课文2', '课文3'])
        self.assertEqual(checked['scope']['excluded_topics'], ['课文4'])
        self.assertEqual(checked['questions'], [])

    def test_coverage_invalid_nodes_and_fake_quotes_fail_closed(self):
        nodes, sources, raw, original = fixture()
        for modify in [lambda p:p.update(source_coverage=[]), lambda p:p['scope'].update(exclude_node_ids=['invented']),
                       lambda p:p['requirements'][0]['evidence'][0].update(quote='错误原文'),
                       lambda p:p['requirements'][0].update(question_ids=['invented']),
                       lambda p:p['requirements'][0].update(node_ids=['invented'])]:
            p=copy.deepcopy(original); modify(p)
            with self.assertRaises(ValueError): validate_proposal(p,sources,nodes,raw,200)

    def test_scores_change_only_in_candidate_and_total_stays_fixed(self):
        nodes,sources,raw,p=fixture(); before=copy.deepcopy(raw)
        p['adjustments']=[{'question_id':'q-1','kind':None,'score_x100':80,'requirement_ids':['r1'],'reason':'候选调整'},
                          {'question_id':'q-2','kind':None,'score_x100':120,'requirement_ids':['r1'],'reason':'保持总分'}]
        checked=validate_proposal(p,sources,nodes,raw,200)
        self.assertEqual(raw,before)
        self.assertEqual(checked['structure']['sections'][0]['questions'][0]['score_x100'],80)
        p['adjustments'][1]['score_x100']=130
        with self.assertRaises(ValueError):validate_proposal(p,sources,nodes,raw,200)

    def test_no_silent_source_truncation(self):
        text='第七条要求必须保留。'*1500
        rows=chunks('doc',text,'测试')
        self.assertGreater(len(rows),1)
        self.assertEqual(''.join(row['text'] for row in rows),text)

    def test_unknown_usage_holds_budget_and_repeated_ref_is_rejected(self):
        state={'limit_tokens':100,'calls':{}}
        reserve_state(state,'a',60);settle_state(state,'a',{},'UNKNOWN')
        with self.assertRaises(BudgetUnavailable):reserve_state(state,'b',50)
        with self.assertRaises(BudgetUnavailable):reserve_state(state,'a',10)
        settle_state(state,'a',{'total_tokens':20},'SUCCEEDED')
        reserve_state(state,'b',50)
        self.assertEqual(state['calls']['a']['actual'],20)
