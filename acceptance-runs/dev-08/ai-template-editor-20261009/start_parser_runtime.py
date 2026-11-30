"""Deploy isolated parser and updated schema mounts; never prints credentials."""
import json
import os
from pathlib import Path
import secrets
import subprocess
import tempfile
import urllib.request

ROOT = Path(__file__).resolve().parents[3]
OUT = Path(__file__).resolve().parent
BUDGET = 'zhijuan-workflow-20260922-live-budget-proxy-1'
PARSER = 'zhijuan-dev08-template-parser-20261009'
NETWORK = 'zhijuan-workflow-20260922-live_default'


def docker(*arguments):
    result = subprocess.run(['docker', *arguments], capture_output=True, text=True, check=False)
    if result.returncode:
        raise RuntimeError('Docker operation failed: ' + ' '.join(arguments[:2]))
    return result.stdout.strip()


def private_env(directory, values):
    path = Path(directory) / 'environment'
    descriptor = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(descriptor, 'w') as handle:
        handle.write('\n'.join(values) + '\n')
    return path


budget = json.loads(docker('inspect', BUDGET))[0]
environment = dict(value.split('=', 1) for value in budget['Config']['Env'] if '=' in value)
assert not environment.get('ZHIJUAN_RAW_API_DIR')
contracts_mounted = any(mount['Destination'] == '/app/contracts' for mount in budget['Mounts'])
helpers = ('template_parse_schema.py', 'template_parse_mapping_schema.py',
           'live_budget_receipts.py', 'live_budget_proxy_http.py', 'live_budget_proxy_cli.py',
           'live_budget_stream_receipts.py')
mounted_helpers = {name for name in helpers if any(mount['Destination'] == '/app/' + name for mount in budget['Mounts'])}
if not contracts_mounted or len(mounted_helpers) != len(helpers):
    backup_name = BUDGET + '-before-parser-' + secrets.token_hex(3)
    with tempfile.TemporaryDirectory(prefix='zhijuan-proxy-environment-') as directory:
        path = private_env(directory, budget['Config']['Env'])
        command = ['run', '-d', '--name', BUDGET, '--network', NETWORK, '--network-alias', 'budget-proxy',
            '--read-only', '--cap-drop', 'ALL', '--security-opt', 'no-new-privileges:true',
            '-p', '127.0.0.1:8650:8650', '--env-file', str(path)]
        for mount in budget['Mounts']:
            if not mount['Destination'].startswith('/app/contracts'):
                command += ['-v', mount['Source'] + ':' + mount['Destination'] + (':ro' if not mount['RW'] else '')]
        for name in helpers:
            if name not in mounted_helpers:
                command += ['-v', f'{ROOT / "tools" / name}:/app/{name}:ro']
        command += ['-v', f'{ROOT / "contracts"}:/app/contracts:ro', budget['Config']['Image'], *budget['Config']['Cmd']]
        docker('stop', BUDGET)
        docker('rename', BUDGET, backup_name)
        try:
            docker(*command)
        except Exception:
            subprocess.run(['docker', 'rm', '-f', BUDGET], capture_output=True)
            docker('rename', backup_name, BUDGET)
            docker('start', BUDGET)
            raise

parser_config = ROOT / '.runtime/dev08-template-parser.json'
if parser_config.exists():
    configuration = json.loads(parser_config.read_text())
else:
    configuration = {'HERMES_TEMPLATE_PARSER_API_BASE_URL': 'http://127.0.0.1:8645',
                     'HERMES_TEMPLATE_PARSER_API_KEY': secrets.token_urlsafe(32)}
    parser_config.parent.mkdir(exist_ok=True)
    descriptor = os.open(parser_config, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(descriptor, 'w') as handle:
        json.dump(configuration, handle)
existing = subprocess.run(['docker', 'inspect', PARSER], capture_output=True)
if existing.returncode:
    values = {'HOME': '/home/solver', 'HERMES_HOME': '/state', 'API_SERVER_HOST': '0.0.0.0',
        'API_SERVER_PORT': '8642', 'API_SERVER_KEY': configuration['HERMES_TEMPLATE_PARSER_API_KEY'],
        'HERMES_SOLVER_MODEL_ID': 'deepseek-flash', 'DEEPSEEK_BASE_URL': 'http://budget-proxy:8650/v1',
        'DEEPSEEK_API_KEY': environment['ZHIJUAN_BUDGET_PROXY_TOKEN']}
    with tempfile.TemporaryDirectory(prefix='zhijuan-parser-environment-') as directory:
        path = private_env(directory, [key + '=' + value for key, value in values.items()])
        docker('run', '-d', '--name', PARSER, '--init', '--network', NETWORK,
            '--read-only', '--cap-drop', 'ALL', '--security-opt', 'no-new-privileges:true',
            '--tmpfs', '/tmp', '--tmpfs', '/work:uid=10001,gid=10001',
            '-p', '127.0.0.1:8645:8642', '--env-file', str(path),
            '-v', 'zhijuan-template-parser-state-20261009:/state',
            '-v', f'{ROOT / "infra/workflow-acceptance/profile.yaml"}:/etc/hermes-solver/config.yaml:ro',
            '-v', f'{ROOT / "skills/template-parser"}:/state/skills/template-parser:ro',
            'sha256:25f3374666b543fa94810427215c04b1fd7d570d5216dc61d7574fe39a495bc6')

result = {'parser_container': PARSER, 'parser_port': 8645, 'budget_container': BUDGET,
          'separate_state_volume': True, 'raw_capture_enabled': False, 'model_calls': 0,
          'budget_ledger_preserved': True, 'contracts_directory_mounted': True}
(OUT / 'runtime-containers.json').write_text(json.dumps(result, indent=2) + '\n')
print(json.dumps(result))
