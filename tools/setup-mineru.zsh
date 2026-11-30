#!/bin/zsh
# Install/read weights only during setup, never in a teacher's parse process.
emulate -L zsh
set -euo pipefail
root=${0:A:h:h}
runtime_dir=${ZHIJUAN_MINERU_DIR:-"$root/.runtime/mineru"}
mkdir -p "$runtime_dir/home"
if [[ ! -x "$runtime_dir/venv/bin/python" ]]; then
  "${PYTHON312:-python3.12}" -m venv "$runtime_dir/venv"
fi
if ! "$runtime_dir/venv/bin/python" -c 'from importlib.metadata import version; assert version("mineru")=="4.0.12"' 2>/dev/null; then
  "$runtime_dir/venv/bin/python" -m pip install -r "$root/install/mineru-4.0.12.lock"
fi
"$runtime_dir/venv/bin/python" -m pip check
export MINERU_HOME="$runtime_dir/home"
export MINERU_CONFIG="$MINERU_HOME/config.yaml"
"$runtime_dir/venv/bin/python" - "$runtime_dir" <<'PY'
import json,sys
from pathlib import Path
root=Path(sys.argv[1]).resolve()
(root/'home/config.yaml').write_text('model:\n  base_dir: '+json.dumps(str(root/'models'))+
    '\n  small_backend: onnx\nllm_aided:\n  features:\n    title_leveling: false\n    cross_page_table_cell_merge: false\n')
PY
"$runtime_dir/venv/bin/mineru-kit" models download --tier basic --small-backend onnx --source "${MINERU_SETUP_SOURCE:-auto}"
"$runtime_dir/venv/bin/mineru-kit" models show
