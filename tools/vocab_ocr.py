"""Bounded local OCR built from the versioned Chinese-first Vision source."""
import hashlib
import os
from pathlib import Path
import shutil
import subprocess
import sys
import threading

ROOT = Path(__file__).resolve().parents[1]
SOURCE = Path(__file__).with_name('mac_vision_ocr.swift')
OCR_BIN = ROOT / '.runtime/native-ocr' / ('mac_vision_ocr-' + hashlib.sha256(SOURCE.read_bytes()).hexdigest()[:16])
_BUILD_LOCK = threading.Lock()


def _environment() -> dict[str, str]:
    return {key: os.environ[key] for key in ('PATH', 'HOME', 'TMPDIR') if key in os.environ}


def _binary(timeout_seconds: float = 90) -> Path:
    if sys.platform != 'darwin':
        raise RuntimeError('本地图片OCR需要macOS Vision；当前环境不支持')
    with _BUILD_LOCK:
        if OCR_BIN.is_file():
            return OCR_BIN
        compiler = shutil.which('xcrun')
        if not compiler:
            raise RuntimeError('本地图片OCR需要已安装的Apple命令行开发工具')
        OCR_BIN.parent.mkdir(parents=True, exist_ok=True)
        temporary = OCR_BIN.with_name(OCR_BIN.name + f'.{os.getpid()}.tmp')
        try:
            result = subprocess.run([compiler, 'swiftc', str(SOURCE), '-O', '-o', str(temporary)],
                capture_output=True, timeout=timeout_seconds, check=False, env=_environment())
            if result.returncode or not temporary.is_file():
                raise RuntimeError('本地图片OCR编译失败')
            temporary.replace(OCR_BIN)
        except (OSError, subprocess.TimeoutExpired) as exc:
            raise RuntimeError('本地图片OCR编译失败或超时') from exc
        finally:
            temporary.unlink(missing_ok=True)
    return OCR_BIN


def prepare_ocr(*, compile_timeout_seconds: float = 90) -> None:
    """Build the cached OCR binary once before a bounded multi-page batch."""
    _binary(compile_timeout_seconds)


def run_ocr(image_path: str, *, timeout_seconds: float = 45, compile_timeout_seconds: float = 90) -> str:
    """运行原生 OCR 提取页面文字"""
    if not Path(image_path).exists():
        return ""
    try:
        proc = subprocess.run(
            [str(_binary(compile_timeout_seconds)), str(image_path)],
            capture_output=True,
            text=True,
            timeout=timeout_seconds, check=False, env=_environment(),
        )
        if proc.returncode:
            raise RuntimeError('本地图片OCR识别失败')
        return proc.stdout or ""
    except (OSError, subprocess.TimeoutExpired) as exc:
        raise RuntimeError('本地图片OCR识别失败或超时') from exc
