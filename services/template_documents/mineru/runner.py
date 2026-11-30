"""Read a document offline in a disposable directory with no service credentials."""

from contextlib import contextmanager
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
from .limits import parser_slot, wait_for_parser

ROOT = Path(__file__).resolve().parents[3]
VERSION = "mineru-4.0.12"


def _isolated(python, models, root, args):
    runtime = python.parent.parent.resolve()
    base = python.resolve().parent.parent
    if sys.platform == "darwin" and shutil.which("sandbox-exec"):
        quote = lambda path: json.dumps(str(path))
        rules = [
            "(version 1)",
            "(allow default)",
            "(deny network*)",
            f"(deny file-read* (subpath {quote(Path.home())}))",
            "(allow file-read-metadata)",
            "(deny file-write*)",
            '(allow file-write* (literal "/dev/null"))',
            f"(allow file-write* (subpath {quote(root)}))",
        ]
        for directory in (runtime, base, models, root):
            rules.append(f"(allow file-read* (subpath {quote(directory)}))")
        return ["sandbox-exec", "-p", "\n".join(rules), str(runtime / "bin/python"), *args]
    if sys.platform.startswith("linux") and shutil.which("bwrap"):
        cmd = ["bwrap", "--die-with-parent", "--unshare-net", "--proc", "/proc", "--dev", "/dev"]
        for directory in (
            Path("/usr"),
            Path("/lib"),
            Path("/lib64"),
            Path("/etc/fonts"),
            base,
            runtime,
            models,
        ):
            if directory.exists():
                cmd.extend(["--ro-bind", str(directory), str(directory)])
        return [*cmd, "--bind", str(root), str(root), "--chdir", str(root), str(runtime / "bin/python"), *args]
    raise RuntimeError("MINERU_ISOLATION_UNAVAILABLE")


@contextmanager
def read_document(data, suffix, deadline):
    installation = Path(os.getenv("ZHIJUAN_MINERU_DIR", ROOT / ".runtime/mineru")).resolve()
    python = installation / "venv/bin/python"
    models = installation / "models"
    if not python.is_file() or (suffix != ".docx" and not (models / "MinerU-4_models_onnx").is_dir()):
        raise RuntimeError("MINERU_RUNTIME_UNAVAILABLE")
    with parser_slot(installation, deadline), tempfile.TemporaryDirectory(prefix="zhijuan-mineru-") as tmp:
        root = Path(tmp).resolve()
        (root / "export").mkdir()
        source = root / ("source" + suffix)
        source.write_bytes(data)
        shutil.copyfile(Path(__file__).with_name("child.py"), root / "reader.py")
        shutil.copyfile(Path(__file__).with_name("svg_export.py"), root / "svg_export.py")
        model_view = root / "models"
        model_view.mkdir()
        if models.is_dir():
            (model_view / "MinerU-4_models_onnx").symlink_to(
                models / "MinerU-4_models_onnx", target_is_directory=True
            )
        config = root / "config.yaml"
        config.write_text(
            "model:\n  base_dir: "
            + json.dumps(str(model_view))
            + "\n  small_backend: onnx\nllm_aided:\n  features:\n    title_leveling: false\n    cross_page_table_cell_merge: false\n"
        )
        env = {
            "PATH": os.defpath,
            "HOME": tmp,
            "TMPDIR": tmp,
            "LANG": "en_US.UTF-8",
            "MINERU_HOME": tmp,
            "MINERU_CONFIG": str(config),
            "HF_HUB_OFFLINE": "1",
            "OMP_NUM_THREADS": "2",
            "OPENBLAS_NUM_THREADS": "1",
            "PYTHONDONTWRITEBYTECODE": "1",
        }
        proc = subprocess.Popen(
            _isolated(python, models, root, ["-I", "reader.py", source.name]),
            cwd=root,
            env=env,
            start_new_session=True,
            stdin=subprocess.DEVNULL,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        if wait_for_parser(proc, deadline):
            error = root / "error.json"
            if error.is_file() and not error.is_symlink() and error.stat().st_size < 1024:
                try:
                    if json.loads(error.read_bytes()).get("code") == "MINERU_IMAGE_INVALID":
                        raise RuntimeError("MINERU_IMAGE_INVALID")
                except (ValueError, AttributeError):
                    pass
            raise RuntimeError("MINERU_PARSE_FAILED")
        export = root / "export"
        path = (export / "middle_json.json").resolve()
        if not path.is_relative_to(root) or not path.is_file() or path.stat().st_size > 32 * 1024 * 1024:
            raise ValueError("MINERU_OUTPUT_INVALID")
        result = json.loads(path.read_bytes())
        if result.get("is_full_document") is not True or not result.get("pages"):
            raise ValueError("MINERU_OUTPUT_INCOMPLETE")
        yield result, export
