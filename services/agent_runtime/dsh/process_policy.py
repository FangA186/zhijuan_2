"""Restrict new file-reading roles to one workspace and the configured model endpoint."""
import json
import os
from pathlib import Path
import shutil
import socket
import sys
import tempfile
from urllib.parse import urlparse


def command_environment(client):
    env = dict(os.environ)
    command = [client.dsh_bin, '--profile', 'sdk']
    if getattr(client, 'restricted_workspace', False):
        if sys.platform != 'darwin' or not shutil.which('sandbox-exec'):
            raise ValueError('DSH_MATERIAL_ISOLATION_UNAVAILABLE')
        workspace, home = Path(client.cwd).resolve(), Path(client.dsh_home).resolve()
        tmp = workspace / 'tmp'
        tmp.mkdir(exist_ok=True)
        env = {key: value for key, value in env.items()
               if key in {'PATH', 'LANG', 'LC_ALL', 'TZ', 'DSH_PRIMARY_RUNTIME'}}
        env.update(HOME=str(home), TMPDIR=str(tmp), PYTHONDONTWRITEBYTECODE='1')
        endpoint = urlparse(client.base_url or 'https://api.deepseek.com')
        if endpoint.scheme not in {'http', 'https'} or not endpoint.hostname:
            raise ValueError('DSH_MODEL_ENDPOINT_INVALID')
        port = endpoint.port or (443 if endpoint.scheme == 'https' else 80)
        if endpoint.hostname not in {'localhost', '127.0.0.1', '::1'}:
            raise ValueError('DSH_RESTRICTED_REQUIRES_LOCAL_PROVIDER_TRANSPORT')

        rules = ['(version 1)', '(allow default)',
                 '(deny file-read* (subpath "/Users") (subpath "/Volumes") (subpath "/private/tmp") (subpath "/private/var/folders"))',
                 '(allow file-read-metadata)', '(deny file-write*)', '(deny network*)']
        readable = [workspace, home, Path('/System'), Path('/Library'), Path('/usr'),
                    Path('/bin'), Path('/sbin'), Path('/opt/homebrew'), Path('/Applications'),
                    Path('/private/etc'), Path('/private/var/db'), Path('/dev')]
        runtime = env.get('DSH_PRIMARY_RUNTIME')
        if runtime:
            root = Path(runtime).resolve()
            if root in {Path('/'), Path.home(), Path.home().parent}:
                raise ValueError('DSH_RUNTIME_ROOT_TOO_BROAD')
            readable.append(root)
        if getattr(client, 'allow_repo_python_mcp', False):
            repo_root = Path(__file__).resolve().parents[3]
            env['PYTHONPATH'] = str(repo_root)
            env['ZHIJUAN_OUTER_SANDBOX'] = '1'
            rules.append(f'(allow file-read* (literal {json.dumps(str(repo_root))}))')
            for sub in (repo_root / 'services', repo_root / 'contracts', repo_root / 'configs',
                        Path(sys.prefix).resolve(), Path(sys.base_prefix).resolve()):
                if sub.exists():
                    readable.append(sub)
            venv_link = Path(sys.executable).parent.parent
            if venv_link.exists():
                readable.append(venv_link)
            soffice = shutil.which('soffice')
            if soffice:
                sroot = Path(soffice).resolve().parents[2]
                if sroot not in {Path('/'), Path.home(), Path.home().parent}:
                    readable.append(sroot)
        if getattr(client, 'ppt_master', False):
            from services.presentations.package import SKILL, PYTHON
            readable.extend([SKILL, PYTHON.parent.parent, PYTHON.resolve().parent.parent])
            env['PATH'] = f'{PYTHON.parent}:/opt/homebrew/bin:/usr/bin:/bin'
        for root in readable:
            rules.append(f'(allow file-read* (subpath {json.dumps(str(root))}))')
        write_roots = (tmp, home) if getattr(client, 'read_only_workspace', False) else (workspace, home)
        for root in write_roots:
            rules.append(f'(allow file-write* (subpath {json.dumps(str(root))}))')
        rules.extend(['(allow file-write* (literal "/dev/null"))',
                      f'(deny file-write* (subpath {json.dumps(str(workspace / "materials"))}))'])
        # Electron resolves the OS temporary-directory inode while importing
        # image blocks. Permit that directory only, never its children or writes.
        temp_root = Path(tempfile.gettempdir()).resolve()
        for directory in (temp_root, *temp_root.parents):
            rules.append(f'(allow file-read* (literal {json.dumps(str(directory))}))')
        rules.append(f'(allow network-outbound (remote tcp "localhost:{port}"))')
        command = ['sandbox-exec', '-p', '\n'.join(rules), *command]
    env['DSH_HOME'] = client.dsh_home
    env.pop('DEEPSEEK_BASE_URL', None)
    env.pop('DEEPSEEK_API_KEY', None)
    if client.base_url:
        env['DEEPSEEK_BASE_URL'] = client.base_url
    if client.api_key:
        env['DEEPSEEK_API_KEY'] = client.api_key
    return command, env
