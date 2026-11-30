import json
import unittest
from pathlib import Path
from unittest.mock import patch
import tools.deepseek_json_contract as strict_contract
from tools.deepseek_json_contract import prepare_strict_request, unwrap_strict_response, FUNCTION_NAME, STRUCTURE_FUNCTION_NAME, COMMAND_FUNCTION_NAME, strict_schema, output_schema
from tools.live_budget_proxy import forward_upstream


class StrictJsonOutputTests(unittest.TestCase):
    def test_untyped_enum_and_const_have_an_explicit_provider_type(self):
        self.assertEqual(strict_schema({'enum': ['basic', 'medium']}), {'enum': ['basic', 'medium'], 'type': 'string'})
        self.assertEqual(strict_schema({'const': 0}), {'enum': [0], 'type': 'integer'})
        self.assertEqual(strict_schema({'const': False}), {'enum': [False], 'type': 'boolean'})
        with self.assertRaises(ValueError):
            strict_schema({'enum': ['text', None]})
        for role in ('planner', 'author', 'reviewer', 'solver'):
            def visit(node):
                if isinstance(node, dict):
                    if 'enum' in node:
                        self.assertTrue(any(key in node for key in ('type', 'anyOf', '$ref')))
                    for value in node.values():
                        visit(value)
                elif isinstance(node, list):
                    for value in node:
                        visit(value)
            visit(output_schema(role))

    def test_provider_request_is_strict_and_response_is_only_unwrapped(self):
        candidate = {'public': {'kind': 'multiple_choice'}, 'private': {'answers': []}}
        response = {'usage': {'total_tokens': 12}, 'choices': [{'finish_reason': 'tool_calls',
                    'message': {'tool_calls': [{'function': {'name': FUNCTION_NAME,
                                 'arguments': json.dumps(candidate)}}]}}]}
        class Reply:
            status = 200
            def __enter__(self): return self
            def __exit__(self, *args): pass
            def read(self): return json.dumps(response).encode()
        with patch('tools.live_budget_upstream.urllib.request.urlopen', return_value=Reply()) as send:
            status, result = forward_upstream(json.dumps({'model':'deepseek-flash',
                'messages':[{'role':'system','content':'Role: author.'}],
                'response_format':{'type':'json_object'}}).encode(), 'test')
        request = send.call_args.args[0]
        body = json.loads(request.data)
        self.assertIn('/beta/chat/completions', request.full_url)
        self.assertTrue(body['tools'][0]['function']['strict'])
        self.assertNotIn('response_format', body)
        self.assertEqual(status, 200)
        result = json.loads(result)
        self.assertEqual(json.loads(result['choices'][0]['message']['content']), candidate)
        self.assertEqual(result['usage']['total_tokens'], 12)
        self.assertNotIn('tool_calls', result['choices'][0]['message'])

    def test_invalid_or_truncated_output_never_becomes_success(self):
        for reason, name, arguments in [('length',FUNCTION_NAME,'{"result":{}}'),
                                        ('tool_calls','other','{"result":{}}'),
                                        ('tool_calls',FUNCTION_NAME,'broken')]:
            envelope={'choices':[{'finish_reason':reason,'message':{'tool_calls':[{
                'function':{'name':name,'arguments':arguments}}]}}]}
            result=json.loads(unwrap_strict_response(json.dumps(envelope).encode()))
            self.assertEqual(result['choices'][0]['message']['content'],'')

    def test_schema_is_closed_and_call_has_no_executable_tool(self):
        body=prepare_strict_request({'messages':[{'role':'system','content':'Role: author.'}],'stop':['}']})
        self.assertNotIn('stop',body)
        self.assertEqual(body['tool_choice']['function']['name'],FUNCTION_NAME)
        def visit(node):
            if isinstance(node,dict):
                if node.get('type')=='object':
                    self.assertFalse(node['additionalProperties'])
                    self.assertEqual(set(node['required']),set(node['properties']))
                for value in node.values():visit(value)
            elif isinstance(node,list):
                for value in node:visit(value)
        visit(body['tools'][0]['function']['parameters'])
        author = prepare_strict_request({'messages':[{'role':'system','content':'Role: author.'}]})
        schema = author['tools'][0]['function']['parameters']
        self.assertEqual(set(schema['properties']), {'public','private'})
        visit(schema)

    def test_role_routing_requires_one_system_only_marker(self):
        with self.assertRaises(ValueError):
            prepare_strict_request({'messages':[{'role':'user','content':'Role: template_parser.'}]})
        with self.assertRaises(ValueError):
            prepare_strict_request({'messages':[{'role':'system','content':'Role: author. Role: template_parser.'}]})

    def test_workbench_structure_role_forces_its_tool_and_rejects_text(self):
        body = prepare_strict_request({'model': 'deepseek-flash', 'thinking': {'type': 'disabled'},
            'messages': [{'role': 'system', 'content': 'Role: template_structure_parser. Run-Ref: workbench-structure-test'},
                         {'role': 'user', 'content': '{}'}]})
        self.assertEqual(body['tool_choice']['function']['name'], STRUCTURE_FUNCTION_NAME)
        self.assertTrue(body['tools'][0]['function']['strict'])
        self.assertIn('sections', output_schema('template_structure_parser')['properties'])
        response = {'choices': [{'finish_reason': 'stop', 'message': {'content': '{"schema_version":1}'}}]}
        decoded = json.loads(unwrap_strict_response(json.dumps(response).encode(), require_tool=True,
                                                     expected_function=STRUCTURE_FUNCTION_NAME))
        self.assertEqual(decoded['choices'][0]['message']['content'], '')
        command = prepare_strict_request({'model': 'deepseek-flash', 'thinking': {'type': 'disabled'},
            'messages': [{'role': 'system', 'content': 'Role: workbench_command.'},
                         {'role': 'user', 'content': '{}'}]})
        self.assertEqual(command['tool_choice']['function']['name'], COMMAND_FUNCTION_NAME)
        self.assertTrue(command['tools'][0]['function']['strict'])

    def test_workbench_schemas_load_from_repo_and_container_contract_dirs(self):
        original_read_text = Path.read_text

        def container_read_text(path, *args, **kwargs):
            if path.parent == Path('/app/contracts'):
                path = Path('contracts') / path.name
            return original_read_text(path, *args, **kwargs)

        layouts = [('repo', strict_contract.__file__), ('container', '/app/deepseek_json_contract.py')]
        for layout, module_file in layouts:
            with self.subTest(layout=layout):
                output_schema.cache_clear()
                with patch.object(strict_contract, '__file__', module_file):
                    if layout == 'container':
                        original_exists = Path.exists

                        def container_exists(path):
                            if path == Path('/contracts/candidate.schema.json'):
                                return False
                            return original_exists(path)

                        with patch.object(Path, 'exists', container_exists), \
                                patch.object(Path, 'read_text', container_read_text):
                            schemas = {role: output_schema(role) for role in
                                       ('template_structure_parser', 'workbench_command')}
                    else:
                        schemas = {role: output_schema(role) for role in
                                   ('template_structure_parser', 'workbench_command')}
                self.assertIn('sections', schemas['template_structure_parser']['properties'])
                self.assertIn('operation', schemas['workbench_command']['properties'])
        output_schema.cache_clear()
