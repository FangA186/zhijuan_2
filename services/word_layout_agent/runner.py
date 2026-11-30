"""Bounded AI Word layout editor runner backed by DSH + stdio word_layout MCP server."""
from datetime import datetime, timedelta, timezone
from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path
import tempfile
from uuid import uuid4
from zipfile import ZipFile

from lxml import etree as ET

from services.agent_runtime.contract import AgentRequest
from services.agent_runtime.factory import get_agent_runner
from services.agent_runtime.skills import skill_for_role
from .block_map import A_BLIP, build_block_map, frozen_block_hashes
from .renderer import render_docx_pages
from .tools_commit import validate_docx_candidate
from .workspace_bridge import register_layout_workspace, unregister_layout_workspace


def _preserved_image_count(working_docx, content):
    with ZipFile(BytesIO(working_docx)) as pkg:
        root = ET.fromstring(pkg.read('word/document.xml'))
    actual = len(root.findall('.//' + A_BLIP))
    content_imgs = sum(
        n.get('kind') == 'image' and n.get('asset') is not None
        for n in (content or {}).get('nodes') or []
    )
    return max(0, actual - content_imgs)


def _as_vision_inputs(rendered, prefix):
    return [
        {
            'paragraph_id': f'{prefix}_page_{p["page"]}',
            'relationship_id': f'{prefix}_p{p["page"]}',
            'sha256': p['sha256'],
            'media_type': p['media_type'],
            'data_base64': p['data_base64'],
        }
        for p in rendered.get('pages') or []
    ]


def _compact_block_map(bmap):
    return {
        'block_count': bmap['block_count'],
        'geometry': bmap['geometry'],
        'blocks': [
            {
                'block_id': b['block_id'],
                'tag': b['tag'],
                'zone': b['zone'],
                'text_preview': b['text_preview'][:80],
                'font_size_pt': b.get('font_size_pt'),
                'keep_next': b.get('keep_next'),
                'has_column_break': b.get('has_column_break'),
                'has_drawing': b.get('has_drawing'),
            }
            for b in bmap['blocks'][:160]
        ],
    }


def run_word_layout_agent(source_docx, working_docx, content, spec, *, mode='auto_review',
                          instruction='', scoring=None, adapter=None, task_ref=None,
                          budget_group_id=None, emit_event=None, cancellation_requested=None,
                          max_iterations=12, timeout_seconds=180, include_source_pages=False):
    """Run one bounded AI layout audit/edit session and independently re-validate any commit."""
    if mode not in {'auto_review', 'teacher_edit'}:
        raise ValueError(f'不支持的排版模式：{mode}')
    if mode == 'teacher_edit' and not (instruction or '').strip():
        raise ValueError('请填写具体的版式调整指令')

    bmap = build_block_map(working_docx, content)
    frozen_ids = [b['block_id'] for b in bmap['blocks'] if b['zone'] == 'FROZEN_TEMPLATE']
    frozen_hashes = frozen_block_hashes(working_docx, frozen_ids)
    preserved_images = _preserved_image_count(working_docx, content)
    effective_source = source_docx or working_docx

    rendered_work = render_docx_pages(working_docx, max_pages=2)
    vision = _as_vision_inputs(rendered_work, 'working')
    if include_source_pages and effective_source != working_docx:
        try:
            rendered_src = render_docx_pages(effective_source, max_pages=2)
            vision = _as_vision_inputs(rendered_src, 'source') + vision
        except Exception:
            pass

    skill = skill_for_role('word_layout_editor')
    ref = task_ref or f'word-layout-{uuid4().hex[:12]}'
    deadline = (datetime.now(timezone.utc) + timedelta(seconds=max(30, int(timeout_seconds)))).isoformat()
    exec_adapter = adapter or get_agent_runner()
    payload = {
        'skill_instructions': skill.system_prompt,
        'mode': mode,
        'instruction': (instruction or '').strip(),
        'paper_title': (content or {}).get('title') or '',
        'page_count': rendered_work['page_count'],
        'columns': rendered_work['columns'],
        'telemetry_warnings': rendered_work['warnings'],
        'page_telemetry': [
            {'page': p['page'], 'column_fill_ratios': p['telemetry']['column_fill_ratios']}
            for p in rendered_work['pages']
        ],
        'block_map': _compact_block_map(bmap),
    }
    request = AgentRequest(
        task_ref=ref,
        provider='deepseek-official',
        model_id=getattr(exec_adapter, 'default_model', '') or 'deepseek-flash',
        role='word_layout_editor',
        input_payload=payload,
        schema_name='word-layout-edit-v1',
        skill_bundle_hash=sha256(skill.raw_content.encode('utf-8')).hexdigest(),
        policy_hash=sha256(f'word_layout_editor:{mode}'.encode()).hexdigest(),
        max_iterations=max(4, min(20, int(max_iterations))),
        deadline_utc=deadline,
        capability_grant_ref='word-layout-mcp-v1',
        budget_group_id=budget_group_id,
        budget_required=bool(budget_group_id),
        vision_inputs=tuple(vision),
    )

    with tempfile.TemporaryDirectory(prefix='wl-stage-') as stage_root:
        stage = Path(stage_root)
        (stage / 'source.docx').write_bytes(effective_source)
        (stage / 'working.docx').write_bytes(working_docx)
        (stage / 'manifest.json').write_text(json.dumps({
            'source_docx': 'source.docx',
            'working_docx': 'working.docx',
            'content': content,
            'scoring': scoring,
            'preserved_images': preserved_images,
            'frozen_ids': frozen_ids,
            'frozen_hashes': frozen_hashes,
        }, ensure_ascii=False), encoding='utf-8')
        register_layout_workspace(ref, stage)
        try:
            result = exec_adapter.run_stage(
                request,
                emit_event or (lambda _: None),
                cancellation_requested or (lambda: False),
            )
        finally:
            unregister_layout_workspace(ref)

        usage = dict(result.usage or {})
        if result.status in {'UNKNOWN', 'TIMED_OUT'}:
            return {
                'status': 'UNKNOWN', 'docx': working_docx, 'changed': False,
                'summary': '版式调整状态待核对，未自动重发', 'issues': [],
                'applied_changes': [], 'usage': usage, 'error_code': result.error_code,
            }
        if result.status != 'SUCCEEDED' or not isinstance(result.payload, dict):
            return {
                'status': 'FAILED', 'docx': working_docx, 'changed': False,
                'summary': 'AI 版式调整未完成，已保留原版式', 'issues': [],
                'applied_changes': [], 'usage': usage, 'error_code': result.error_code or 'WORD_LAYOUT_FAILED',
            }

        committed_path = stage / 'committed.docx'
        final_docx = working_docx
        changed = False
        if committed_path.is_file():
            candidate = committed_path.read_bytes()
            validate_docx_candidate(
                effective_source, candidate, content,
                scoring=scoring, preserved_images=preserved_images,
                frozen_ids=frozen_ids, frozen_hashes=frozen_hashes,
            )
            if candidate != working_docx:
                final_docx = candidate
                changed = True

        out_payload = result.payload
        return {
            'status': out_payload.get('status') or ('FIXED' if changed else 'PASS'),
            'docx': final_docx,
            'changed': changed,
            'summary': out_payload.get('summary') or ('已完成版式优化' if changed else '当前版式已整洁'),
            'issues': list(out_payload.get('issues') or []),
            'applied_changes': list(out_payload.get('applied_changes') or []),
            'usage': usage,
            'tool_audit': out_payload.get('tool_audit'),
            'error_code': None,
        }
