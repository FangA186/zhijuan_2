"""In-process workspace staging and harvesting bridge for word_layout_editor DSH runs."""
from dataclasses import replace
from hashlib import sha256
import json
from pathlib import Path
import shutil
import threading

_LOCK = threading.Lock()
_REGISTRY: dict[str, Path] = {}
MAX_DOCX_BYTES = 32 * 1024 * 1024
MAX_RECEIPT_BYTES = 64 * 1024


def register_layout_workspace(task_ref: str, staging_dir: Path) -> None:
    with _LOCK:
        _REGISTRY[task_ref] = Path(staging_dir).resolve()


def unregister_layout_workspace(task_ref: str) -> None:
    with _LOCK:
        _REGISTRY.pop(task_ref, None)


def stage_layout_workspace(task_ref: str, dsh_workspace: str) -> bool:
    """Copy staged source.docx, working.docx, manifest.json into DSH's isolated workspace."""
    with _LOCK:
        src = _REGISTRY.get(task_ref)
    if src is None:
        return False
    dst = Path(dsh_workspace).resolve()
    for name in ('source.docx', 'working.docx', 'manifest.json'):
        src_file = src / name
        if not src_file.is_file():
            raise ValueError(f'WORD_LAYOUT_STAGE_MISSING:{name}')
        shutil.copyfile(src_file, dst / name)
    return True


def _tool_audit(tool_calls):
    rows, committed_called = [], False
    for call in list(tool_calls or [])[:200]:
        if not isinstance(call, dict):
            continue
        name = str(call.get('name') or '')[:80]
        raw = json.dumps(call.get('arguments'), ensure_ascii=False, sort_keys=True, default=str)
        if 'commit_layout_candidate' in name:
            committed_called = True
        rows.append({'name': name, 'arguments_sha256': sha256(raw.encode()).hexdigest()})
    return {'calls': rows, 'commit_tool_called': committed_called, 'workspace_confined': True}


def harvest_layout_output(result, request, dsh_workspace: str, tool_calls=()):
    """Collect committed.docx & receipt from DSH workspace back into the caller's staging dir."""
    if request.role != 'word_layout_editor' or result.status != 'SUCCEEDED':
        return result
    if not isinstance(result.payload, dict):
        return replace(result, status='FAILED', error_code='WORD_LAYOUT_OUTPUT_INVALID')
    root = Path(dsh_workspace).resolve()
    committed = root / 'committed.docx'
    receipt_path = root / 'commit_receipt.json'
    audit = _tool_audit(tool_calls)
    receipt = None
    with _LOCK:
        dst = _REGISTRY.get(request.task_ref)
    if committed.exists() or committed.is_symlink():
        if committed.is_symlink() or not committed.is_file() or committed.stat().st_size > MAX_DOCX_BYTES:
            return replace(result, status='FAILED', error_code='WORD_LAYOUT_COMMIT_INVALID')
        if receipt_path.is_symlink() or not receipt_path.is_file() or receipt_path.stat().st_size > MAX_RECEIPT_BYTES:
            return replace(result, status='FAILED', error_code='WORD_LAYOUT_RECEIPT_INVALID')
        try:
            resolved_c = committed.resolve(strict=True)
            resolved_r = receipt_path.resolve(strict=True)
            if resolved_c.parent != root or resolved_r.parent != root:
                return replace(result, status='FAILED', error_code='WORD_LAYOUT_PATH_ESCAPED')
            receipt = json.loads(receipt_path.read_text(encoding='utf-8'))
            if sha256(committed.read_bytes()).hexdigest() != receipt.get('sha256'):
                return replace(result, status='FAILED', error_code='WORD_LAYOUT_HASH_MISMATCH')
            if dst is not None:
                shutil.copyfile(committed, dst / 'committed.docx')
                shutil.copyfile(receipt_path, dst / 'commit_receipt.json')
        except (OSError, ValueError, TypeError):
            return replace(result, status='FAILED', error_code='WORD_LAYOUT_HARVEST_FAILED')
    return replace(result, payload={
        **result.payload,
        'committed': receipt is not None,
        'commit_receipt': receipt,
        'tool_audit': audit,
    })
