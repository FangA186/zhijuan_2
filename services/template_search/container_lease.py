"""Private per-job runtime handles; never serialize these into public job output."""
from dataclasses import asdict, dataclass, field
import json
import os
from pathlib import Path
import signal
import shlex
import subprocess
from uuid import UUID

ROOT = Path(__file__).resolve().parents[2]


def lease_directory(job_id: str) -> Path:
    if str(UUID(job_id)) != job_id:
        raise ValueError('invalid search runtime job ID')
    root = Path(os.getenv('ZHIJUAN_TEMPLATE_LEASE_DIR', ROOT / '.runtime/template-search-leases')).resolve()
    return root / job_id


def docker(arguments: list[str], *, env=None, required: bool = True) -> str:
    try:
        result = subprocess.run(['docker', *arguments], env=env, capture_output=True,
                                text=True, timeout=45, check=False)
    except (OSError, subprocess.TimeoutExpired) as exc:
        raise RuntimeError('隔离检索容器操作失败') from exc
    if required and result.returncode:
        raise RuntimeError('隔离检索容器操作失败')
    return result.stdout.strip() if result.returncode == 0 else ''


@dataclass
class ContainerLease:
    job_id: str
    base_url: str
    api_key: str = field(repr=False)
    container_id: str
    mcp_pid: int
    mcp_port: int
    mcp_token: str = field(repr=False)
    state: str = 'STARTING'
    verified_mcp_tools: list[str] = field(default_factory=list)
    verified_builtin_tools: list[str] = field(default_factory=list)

    @property
    def hermes_base_url(self) -> str:
        return self.base_url

    def save(self):
        directory = lease_directory(self.job_id)
        directory.mkdir(mode=0o700, parents=True, exist_ok=True)
        os.chmod(directory, 0o700)
        temporary = directory / 'lease.tmp'
        descriptor = os.open(temporary, os.O_CREAT | os.O_TRUNC | os.O_WRONLY, 0o600)
        with os.fdopen(descriptor, 'w') as stream:
            json.dump(asdict(self), stream)
        temporary.replace(directory / 'lease.json')

    def stop(self):
        """Stop only this owned runtime, after the worker has established safe terminal state."""
        owner = docker(['inspect', '--format', '{{index .Config.Labels "zhijuan.search.job"}}',
                        self.container_id], required=False)
        if owner:
            if owner != self.job_id:
                raise RuntimeError('拒绝停止不属于本任务的容器')
            docker(['stop', '--time', '5', self.container_id])
        if self.mcp_pid:
            command = subprocess.run(['ps', '-p', str(self.mcp_pid), '-o', 'command='],
                                     capture_output=True, text=True, check=False).stdout
            arguments = shlex.split(command)
            port_matches = '--port' in arguments and arguments[arguments.index('--port') + 1:] == [str(self.mcp_port), '--no-access-log']
            if 'services.template_search.mcp_http:app' in arguments and port_matches:
                try:
                    os.kill(self.mcp_pid, signal.SIGTERM)
                except ProcessLookupError:
                    pass

    def release(self):
        self.stop()
        # ponytail: retain stopped containers/state for audit; add approved retention cleanup before scaling.
        self.state = 'RELEASED'
        self.save()


def load(job_id: str) -> ContainerLease | None:
    path = lease_directory(job_id) / 'lease.json'
    if not path.exists():
        return None
    if path.is_symlink() or path.stat().st_mode & 0o077:
        raise RuntimeError('检索运行凭据文件权限不安全')
    lease = ContainerLease(**json.loads(path.read_text()))
    if lease.job_id != job_id:
        raise RuntimeError('检索运行任务绑定不一致')
    return lease
