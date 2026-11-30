from copy import deepcopy
from dataclasses import replace
import json
from pathlib import Path
import sqlite3
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import Mock

import jsonschema
from services.workbench.structure_repair_observations import validate_observations
from tests.test_native_proposal_strict_schema import structure_payload, provider_proposal
from tests.test_parser_vision_inputs import request
from tools.deepseek_json_contract import output_schema
from tools.live_budget_responses import configured_model, prepare_request


class RepairProtocolTests(unittest.TestCase):
    def test_only_repair_role_requires_nonnull_proposal(self):
        absent = structure_payload(None)
        jsonschema.validate(absent, output_schema('template_structure_parser'))
        with self.assertRaises(jsonschema.ValidationError):
            jsonschema.validate(absent, output_schema('template_structure_repair'))
        valid = structure_payload(provider_proposal())
        jsonschema.validate(valid, output_schema('template_structure_repair'))
        body = prepare_request({'model': configured_model(), 'input': 'frozen input',
            'instructions': 'Role: template_structure_repair.\nRun-Ref: repair-test'})
        self.assertEqual(body['text']['format']['schema'], output_schema('template_structure_repair'))

    def test_repair_role_keeps_parser_isolation_and_final_contract(self):
        from services.hermes_adapter.adapter import HermesDeepSeekAdapter
        from services.hermes_adapter.run_request import build_run_body
        from services.hermes_adapter.final_payload import decode_final_payload
        role_request = replace(request(()), role='template_structure_repair')
        adapter = HermesDeepSeekAdapter(transport=Mock(base_url='http://author'))
        adapter._template_parser_transport = Mock(base_url='http://parser', api_key='test')
        adapter._solver_transport = Mock(base_url='http://solver')
        adapter.run_stage(role_request)
        dispatched = adapter._template_parser_transport.run_stage.call_args.args[0]
        self.assertIn('Role: template_structure_repair.', build_run_body(dispatched)['instructions'])
        _, error = decode_final_payload(role_request, {'output': json.dumps(structure_payload(None))})
        self.assertIsNotNone(error)
        adapter._template_parser_transport.base_url = 'http://author'
        self.assertEqual(adapter.run_stage(role_request).status, 'FAILED')

    def test_only_resolved_native_observations_can_be_removed(self):
        score = {'field': 'header.total_score_x100', 'reason': 'Unknown score'}
        image = {'field': 'native_binding_proposal.image_structure', 'reason': 'q9 rId12 unavailable'}
        unrelated = {'field': image['field'], 'reason': 'q90 rId120 unavailable'}
        original = {'unresolved': [score, image, unrelated]}
        plan = {'image_stem_repairs': {'p1': {'owner': 'q9', 'relationship_ids': ['rId12']}}}
        validate_observations(original, {'unresolved': [score, unrelated]}, plan)
        for after in ([score], [image, unrelated], [score, {'field': image['field'], 'reason': 'changed'}]):
            with self.assertRaises(ValueError): validate_observations(original, {'unresolved': after}, plan)

    def test_receipt_records_actual_upstream_image_part_count_only(self):
        from tools.live_budget_ledger import reserve
        from tools.live_budget_receipts import bind_receipt, ReceiptConflictError
        from tests.test_live_budget_receipts import provision_ledger
        with TemporaryDirectory() as directory:
            ledger = Path(directory) / 'ledger.sqlite'; provision_ledger(ledger)
            identifier = reserve(ledger)
            body = {'model': configured_model(),
                'instructions': 'Role: template_structure_repair.\nRun-Ref: images-test',
                'input': [{'role': 'user', 'content': [
                    {'type': 'input_image', 'image_url': 'data:image/png;base64,not-logged'}]}]}
            bind_receipt(ledger, identifier, body)
            with sqlite3.connect(ledger) as connection:
                self.assertEqual(connection.execute('SELECT request_image_count FROM reservations WHERE id=?',
                    (identifier,)).fetchone()[0], 1)
            body['input'] = []
            with self.assertRaises(ReceiptConflictError): bind_receipt(ledger, identifier, body)

    def test_only_exact_scoped_image_binding_observation_can_be_removed(self):
        scoped = {'field': 'native_binding_proposal.bindings.xml-p36.images', 'reason': 'Unavailable'}
        unscoped = {'field': 'native_binding_proposal.bindings.xml-p360.images', 'reason': 'Unavailable'}
        score = {'field': 'header.total_score_x100', 'reason': 'Unknown'}
        original = {'unresolved': [scoped, unscoped, score]}
        plan = {'image_stem_repairs': {'xml-p36': {'owner': 'q9', 'relationship_ids': ['rId12']}}}
        validate_observations(original, {'unresolved': [unscoped, score]}, plan)
        for after in ([score], [unscoped], []):
            with self.assertRaises(ValueError): validate_observations(original, {'unresolved': after}, plan)
