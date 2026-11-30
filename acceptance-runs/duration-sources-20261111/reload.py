import os
import signal
import subprocess
import time
from tools.local_runtime import load_dotenv
from tools.local_runtime_config import MQ_CONTAINER, ROOT
from tools.local_runtime_processes import _read_pid_file, _cmdline_for_pid, spawn_process, _write_pid_file
from tools.local_worker_command import worker_command
load_dotenv()
queues = subprocess.check_output(['docker','exec',MQ_CONTAINER,'rabbitmqctl','list_queues','-q',
                                 '-p','zhijuan-local','name','messages_ready','messages_unacknowledged'],text=True)
assert 'generation\t0\t0' in queues
for kind, marker, command in [
    ('worker','services.worker.jobs',worker_command()),
    ('api','uvicorn services.api.main:app',[str(ROOT/'.venv/bin/python'),'-m','uvicorn',
                                         'services.api.main:app','--host','127.0.0.1','--port','8000'])]:
    pid = _read_pid_file(kind)
    assert marker in (_cmdline_for_pid(pid) or '')
    os.kill(pid,signal.SIGTERM)
    for _ in range(150):
        try: os.kill(pid,0)
        except ProcessLookupError: break
        time.sleep(.2)
    else: raise RuntimeError('Still draining')
    process = spawn_process(command,kind)
    _write_pid_file(kind,process.pid)
    print(kind, process.pid)
