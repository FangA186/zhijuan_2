"""Trusted launcher: private MCP host process plus a fresh pinned Hermes container per job."""
import os
from pathlib import Path
import secrets
import shutil
import socket
import subprocess
import sys
import time

import httpx
import yaml

from .container_lease import ContainerLease, ROOT, docker, lease_directory, load
from .container_profile import pinned_image, profile
from .container_manifest import verify


def check_available() -> None:
    if not shutil.which('docker') or not os.getenv('DATABASE_URL') or not os.getenv('DEEPSEEK_API_KEY'):
        raise RuntimeError('独立检索运行需要Docker、数据库与官方搜索配置')
    if docker(['image', 'inspect', '--format', '{{.Id}}', pinned_image()]) != pinned_image():
        raise RuntimeError('固定Hermes镜像不可用')


def _port() -> int:
    with socket.socket() as listener:
        listener.bind(('127.0.0.1', 0))
        return listener.getsockname()[1]


def _start_mcp(lease: ContainerLease, directory: Path) -> None:
    env = {key: os.environ[key] for key in ('PATH', 'HOME', 'LANG', 'TMPDIR') if key in os.environ}
    for key in ('DATABASE_URL', 'DEEPSEEK_API_KEY', 'ZHIJUAN_TEMPLATE_STORE_DIR',
                'ZHIJUAN_TEMPLATE_DNS_MODE', 'ZHIJUAN_DEEPSEEK_SEARCH_MODEL_ID'):
        if key in os.environ:
            env[key] = os.environ[key]
    env.update(ZHIJUAN_SKIP_DOTENV='1', PYTHONPATH=str(ROOT),
               ZHIJUAN_TEMPLATE_SEARCH_JOB_ID=lease.job_id, ZHIJUAN_TEMPLATE_MCP_TOKEN=lease.mcp_token)
    with (directory / 'mcp.log').open('ab') as log:
        process = subprocess.Popen([sys.executable, '-m', 'uvicorn',
            'services.template_search.mcp_http:app', '--host', '127.0.0.1', '--port', str(lease.mcp_port),
            '--no-access-log'], cwd=directory, env=env, stdout=log, stderr=log, start_new_session=True)
    lease.mcp_pid = process.pid
    lease.save()
    deadline = time.monotonic() + 15
    with httpx.Client(timeout=1, trust_env=False) as client:
        while time.monotonic() < deadline:
            if process.poll() is not None:
                break
            try:
                result = client.post(f'http://127.0.0.1:{lease.mcp_port}/mcp',
                    headers={'Authorization': f'Bearer {lease.mcp_token}'},
                    json={'jsonrpc': '2.0', 'id': 1, 'method': 'ping'})
                if result.status_code == 200 and result.json().get('result') == {}:
                    return
            except (httpx.HTTPError, ValueError):
                pass
            time.sleep(0.2)
    raise RuntimeError('独立MCP工具进程未就绪')


def _start_container(lease: ContainerLease, directory: Path, model: str) -> None:
    config = directory / 'config.yaml'
    config.write_text(yaml.safe_dump(profile(model, lease.mcp_port, lease.mcp_token), sort_keys=False))
    os.chmod(config, 0o444)  # Parent directory is private; container gets this one read-only scoped grant.
    name = 'zhijuan-search-' + lease.job_id.replace('-', '')
    env = dict(os.environ, API_SERVER_KEY=lease.api_key)
    args = ['run', '-d', '--init', '--name', name, '--label', f'zhijuan.search.job={lease.job_id}',
        '--label', 'zhijuan.role=template_search', '--read-only', '--cap-drop=ALL',
        '--security-opt=no-new-privileges', '--pids-limit=128', '--memory=2g', '--cpus=2',
        '-p', '127.0.0.1::8642', '--mount', f'type=volume,source={name}-state,target=/state',
        '--mount', f'type=bind,source={config},target=/etc/hermes-solver/config.yaml,readonly',
        '--tmpfs', '/tmp:mode=1777', '--tmpfs', '/work:uid=10001,gid=10001',
        '--tmpfs', '/home/solver:uid=10001,gid=10001',
        '-e', 'API_SERVER_KEY', '-e', 'DEEPSEEK_API_KEY',
        '-e', 'API_SERVER_HOST=0.0.0.0', '-e', 'API_SERVER_PORT=8642',
        '-e', 'HERMES_HOME=/state/profiles/template_search',
        '-e', f'HERMES_SOLVER_MODEL_ID={model}', '-e', 'DEEPSEEK_BASE_URL=https://api.deepseek.com/v1',
        pinned_image(), '/bin/sh', '-c',
        'mkdir -p "$HERMES_HOME"; touch "$HERMES_HOME/.no-bundled-skills"; exec /usr/local/bin/start-hermes-solver']
    lease.container_id = name
    lease.save()
    lease.container_id = docker(args, env=env)
    port = docker(['port', lease.container_id, '8642/tcp']).rsplit(':', 1)[-1]
    if not port.isdigit():
        raise RuntimeError('隔离检索API端口无效')
    lease.base_url = f'http://127.0.0.1:{port}/p/template_search'
    lease.save()
    deadline = time.monotonic() + 30
    with httpx.Client(timeout=1, trust_env=False) as client:
        while time.monotonic() < deadline:
            try:
                if client.get(lease.base_url + '/health').status_code == 200:
                    return
            except httpx.HTTPError:
                pass
            time.sleep(0.3)
    raise RuntimeError('独立Hermes网关未就绪')


def start(job_id: str) -> ContainerLease:
    existing = load(job_id)
    if existing is not None:
        if existing.state != 'READY':
            raise RuntimeError('已有检索运行需核对，不会重复创建')
        return existing
    check_available()
    model = os.getenv('ZHIJUAN_DEEPSEEK_SEARCH_MODEL_ID', 'deepseek-flash')
    if model not in {'deepseek-flash', 'deepseek-v4-pro'}:
        raise RuntimeError('独立检索模型未获支持')
    directory = lease_directory(job_id)
    directory.mkdir(mode=0o700, parents=True, exist_ok=False)
    lease = ContainerLease(job_id, '', secrets.token_urlsafe(36), '', 0, _port(), secrets.token_urlsafe(36))
    lease.save()
    try:
        _start_mcp(lease, directory)
        _start_container(lease, directory, model)
        verify(lease)
        lease.state = 'READY'
        lease.save()
        return lease
    except Exception:
        lease.state = 'STARTUP_FAILED'
        lease.save()
        try:
            lease.stop()
        except RuntimeError:
            pass
        raise
