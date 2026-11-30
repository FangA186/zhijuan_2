import os
import signal
import subprocess
import time
from tools.local_runtime import load_dotenv
from tools.local_runtime_config import MQ_CONTAINER
from tools.local_runtime_processes import _read_pid_file, verify_pid_ownership, spawn_process, _write_pid_file
from tools.local_worker_command import worker_command

load_dotenv()
queues = subprocess.check_output(['docker', 'exec', MQ_CONTAINER, 'rabbitmqctl', 'list_queues',
                                 '-q', '-p', 'zhijuan-local', 'name', 'messages_ready',
                                 'messages_unacknowledged'], text=True)
assert 'generation\t0\t0' in queues
pid = _read_pid_file('worker')
assert verify_pid_ownership(pid)[0]
os.kill(pid, signal.SIGTERM)
for _ in range(150):
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        break
    time.sleep(.2)
else:
    raise RuntimeError('Worker still draining')
process = spawn_process(worker_command(), 'worker')
_write_pid_file('worker', process.pid)
subprocess.run(['launchctl', 'kickstart', '-k', f'gui/{os.getuid()}/com.zhijuan.local.api'], check=True)
print('Idle worker reloaded', pid, process.pid)
