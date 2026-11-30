"""Read and validate actual native-tool output from this run's confined workspace."""
from dataclasses import replace
from hashlib import sha256
from pathlib import Path
import json
from services.draft_first.layout_edit_contract import assert_edits

MAX_OUTPUT = 64_000
READ_TOOLS = {'read', 'read_image', 'glob', 'grep', 'list', 'list_dir'}


def _failed(result, code):
    return replace(result, status='FAILED', error_code=code)


def tool_audit(tool_calls, filename='layout_edits.json'):
    """Persist a compact proof trail; never copy arbitrary tool arguments."""
    rows, written = [], False
    for call in list(tool_calls or [])[:200]:
        if not isinstance(call, dict):
            continue
        name = str(call.get('name') or '')[:60]
        raw = json.dumps(call.get('arguments'), ensure_ascii=False, sort_keys=True, default=str)
        targets = filename in raw
        if targets and name not in READ_TOOLS:
            written = True
        rows.append({'name': name, 'targets_layout_file': targets,
                     'arguments_sha256': sha256(raw.encode()).hexdigest()})
    return {'calls': rows, 'layout_file_written': written, 'workspace_confined': True}


def collect_layout_edits(result, request, workspace, tool_calls=()):
    if request.role == 'word_layout_editor':
        from services.word_layout_agent.workspace_bridge import harvest_layout_output
        return harvest_layout_output(result, request, workspace, tool_calls)
    if request.role != 'layout_visual_reviewer' or result.status != 'SUCCEEDED':
        return result
    if not isinstance(result.payload, dict):
        return _failed(result, 'LAYOUT_TOOL_OUTPUT_INVALID')
    root = Path(workspace).resolve()
    path = root / 'layout_edits.json'
    audit = tool_audit(tool_calls)
    allowed = request.input_payload.get('visual_edit_contract') or {}
    if allowed.get('review_only') is True and (path.exists() or path.is_symlink() or audit['layout_file_written']):
        return _failed(result, 'LAYOUT_TOOL_OUTPUT_INVALID')
    if path.exists() or path.is_symlink():
        if path.is_symlink() or not path.is_file() or path.stat().st_size > MAX_OUTPUT:
            return _failed(result, 'LAYOUT_TOOL_OUTPUT_INVALID')
        try:
            resolved = path.resolve(strict=True)
        except OSError:
            return _failed(result, 'LAYOUT_TOOL_OUTPUT_INVALID')
        if resolved.parent != root or not resolved.is_relative_to(root):
            return _failed(result, 'LAYOUT_TOOL_OUTPUT_INVALID')
        try:
            data = json.loads(path.read_text(encoding='utf-8'))
            edits = assert_edits(data, allowed)
        except (ValueError, OSError, TypeError):
            return _failed(result, 'LAYOUT_TOOL_OUTPUT_INVALID')
        if not audit['layout_file_written']:
            return _failed(result, 'LAYOUT_TOOL_PROOF_MISSING')
    else:
        edits = []
    return replace(result, payload={**result.payload, 'tool_edits': edits, 'tool_audit': audit})
