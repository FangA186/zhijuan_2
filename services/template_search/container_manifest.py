"""Verify the native Hermes tool registry without requesting a model run."""
import json

import httpx

from .container_lease import ContainerLease, docker

EXPECTED = {'mcp__zhijuan_search__web_search', 'mcp__zhijuan_search__web_read'}
MARKER = 'ZHIJUAN_TOOL_MANIFEST='
SCRIPT = '''
import json
from tools.mcp_tool_discovery import discover_mcp_tools
from hermes_cli.config import load_config
from hermes_cli.tools_config import _get_platform_tools
from model_tools import get_tool_definitions
discover_mcp_tools(allowed_mcp_names=['zhijuan_search'])
enabled = sorted(_get_platform_tools(load_config(), 'api_server'))
definitions = get_tool_definitions(enabled_toolsets=enabled, quiet_mode=True)
print('ZHIJUAN_TOOL_MANIFEST=' + json.dumps(sorted(d['function']['name'] for d in definitions)))
'''


def verify(lease: ContainerLease) -> None:
    # The HTTP listing covers builtins; MCP registration must be checked in the native registry.
    with httpx.Client(timeout=5, trust_env=False) as client:
        result = client.get(lease.base_url + '/v1/toolsets',
                            headers={'Authorization': f'Bearer {lease.api_key}'})
        result.raise_for_status()
        builtins = [item['name'] for item in result.json()['data'] if item['enabled']]
    output = docker(['exec', lease.container_id, 'python', '-c', SCRIPT])
    manifests = [line[len(MARKER):] for line in output.splitlines() if line.startswith(MARKER)]
    names = json.loads(manifests[-1]) if manifests else []
    if set(names) != EXPECTED or len(names) != 2 or builtins:
        raise RuntimeError('检索Hermes工具清单不符合隔离要求')
    lease.verified_mcp_tools = names
    lease.verified_builtin_tools = builtins
    lease.save()
