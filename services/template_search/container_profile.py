"""Least-privilege native Hermes profile for one immutable MCP job endpoint."""
import json
from pathlib import Path
import re

ROOT = Path(__file__).resolve().parents[2]


def pinned_image() -> str:
    base = json.loads((ROOT / 'install/hermes-source.lock.json').read_text())
    lock = json.loads((ROOT / 'install/hermes-template-search.lock.json').read_text())
    if lock['base_image_id'] != base['container_image_id'] or lock['hermes_commit'] != base['commit']:
        raise RuntimeError('检索镜像与Hermes基线不一致')
    image = lock['image_id']
    if not re.fullmatch(r'sha256:[0-9a-f]{64}', image):
        raise RuntimeError('Hermes镜像未锁定')
    return image


def profile(model: str, mcp_port: int, mcp_token: str) -> dict:
    return {
        'model': {'provider': 'deepseek', 'default': model, 'streaming': True},
        'gateway': {'standalone': True},
        'platform_toolsets': {'api_server': ['zhijuan_search']}, 'toolsets': [],
        'tools': {'tool_search': {'enabled': 'off'}},
        'agent': {'max_turns': 14, 'api_max_retries': 0, 'auto_recovery_cycles': 0,
                  'reasoning_effort': False},
        'memory': {'memory_enabled': False, 'user_profile_enabled': False},
        'skills': {'write_approval': True},
        'auxiliary': {'title_generation': {'enabled': False, 'model_upgrade_enabled': False}},
        'web': {'keyless_fallback': False, 'keyless_rescue': False},
        'mcp_servers': {'zhijuan_search': {
            'url': f'http://host.docker.internal:{mcp_port}/mcp',
            'headers': {'Authorization': f'Bearer {mcp_token}'},
            'tools': {'include': ['web_search', 'web_read'], 'resources': False, 'prompts': False},
        }},
    }
