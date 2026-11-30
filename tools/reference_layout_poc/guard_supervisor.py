"""Keep an owned session leader alive until the guard freezes and removes it."""
import json
import signal
import subprocess
import sys
import time
from pathlib import Path


def main():
    signal.signal(signal.SIGTERM, signal.SIG_IGN)
    status = Path(sys.argv[1])
    process = subprocess.Popen(sys.argv[2:])
    code = process.wait()
    temporary = status.with_suffix('.tmp')
    temporary.write_text(json.dumps({'returncode': code}))
    temporary.replace(status)
    while True:
        time.sleep(1)


if __name__ == '__main__':
    main()
