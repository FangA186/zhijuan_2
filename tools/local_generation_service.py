"""Entry point shared by the existing generated launchd service wrapper."""
import os
import sys
from tools.local_runtime_config import ROOT, load_dotenv
from tools.local_runtime_processes import _write_pid_file
from tools.local_worker_command import worker_command


def main(kind=None):
    kind = kind or sys.argv[1]
    if kind not in {'worker', 'scheduler'}:
        raise ValueError('unsupported local generation service')
    os.chdir(ROOT)
    load_dotenv()
    _write_pid_file(kind, os.getpid())
    command = (worker_command(ROOT) if kind == 'worker' else
               [str(ROOT / '.venv/bin/python'), '-m', 'services.worker.scheduler'])
    os.execv(command[0], command)


if __name__ == '__main__':
    main()
