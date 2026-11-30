"""Eight constrained atomic OOXML layout tools operating on an isolated working.docx."""
import json
from pathlib import Path

from docx.oxml.ns import qn

from .block_map import build_block_map
from .renderer import render_docx_pages
from .tools_commit import validate_and_commit
from .tools_para_ops import (
    apply_answer_spaces, apply_copy_style, apply_flow_and_breaks, apply_paragraph_layout,
)
from .tools_table_ops import (
    body_children, load_doc_root, save_doc_root, update_anchor_offsets, update_table_element,
)


class WordLayoutSession:
    """Stateful session bound to a single workspace directory containing working.docx."""

    def __init__(self, workspace_dir):
        self.ws = Path(workspace_dir)
        self.manifest = json.loads((self.ws / 'manifest.json').read_text(encoding='utf-8'))
        self.working_path = self.ws / self.manifest['working_docx']
        self.content = self.manifest.get('content')
        self.frozen_ids = set(self.manifest.get('frozen_ids') or ())

    def _read_working(self):
        return self.working_path.read_bytes()

    def _write_working(self, data):
        tmp = self.working_path.with_suffix('.docx.tmp')
        tmp.write_bytes(data)
        tmp.replace(self.working_path)

    def _index_blocks(self, docx_bytes):
        bmap = build_block_map(docx_bytes, self.content, frozen_ids=self.frozen_ids)
        return bmap, {b['block_id']: b for b in bmap['blocks']}

    def _resolve_targets(self, root, by_id, target_ids, *, allow_table=False):
        if not target_ids:
            raise ValueError('target_block_ids 不能为空')
        children = body_children(root)
        resolved = []
        for bid in target_ids:
            info = by_id.get(bid)
            if not info:
                raise ValueError(f'未知块 ID：{bid}')
            if info['zone'] == 'FROZEN_TEMPLATE':
                raise ValueError(f'块 {bid} 属于冻结原模板区域（FROZEN_TEMPLATE），禁止修改')
            el = children[info['index']]
            if not allow_table and el.tag != qn('w:p'):
                raise ValueError(f'块 {bid} 不是段落，无法应用段落级样式工具')
            resolved.append((bid, info, el))
        return resolved

    def inspect_document_map(self, scope=None, block_ids=None):
        bmap, _ = self._index_blocks(self._read_working())
        blocks = bmap['blocks']
        if scope and scope != 'ALL':
            blocks = [b for b in blocks if b['zone'] == scope]
        if block_ids:
            wanted = set(block_ids)
            blocks = [b for b in blocks if b['block_id'] in wanted]
        return {'block_count': len(blocks), 'geometry': bmap['geometry'], 'blocks': blocks}

    def render_preview_pages(self, pages=None):
        return render_docx_pages(self._read_working(), pages=pages, max_pages=8)

    def copy_style_from_block(self, source_block_id, target_block_ids, properties=None):
        raw = self._read_working()
        _, by_id = self._index_blocks(raw)
        if source_block_id not in by_id:
            raise ValueError(f'未知源块 ID：{source_block_id}')
        root = load_doc_root(raw)
        src_el = body_children(root)[by_id[source_block_id]['index']]
        if src_el.tag != qn('w:p'):
            raise ValueError(f'源块 {source_block_id} 不是段落')
        targets = self._resolve_targets(root, by_id, target_block_ids)
        updated, copied = apply_copy_style(src_el, targets, properties)
        self._write_working(save_doc_root(raw, root))
        return {'updated_blocks': updated, 'copied_properties': copied}

    def update_paragraph_layout(self, target_block_ids, **kwargs):
        raw = self._read_working()
        _, by_id = self._index_blocks(raw)
        root = load_doc_root(raw)
        targets = self._resolve_targets(root, by_id, target_block_ids)
        updated = apply_paragraph_layout(targets, **kwargs)
        self._write_working(save_doc_root(raw, root))
        return {'updated_blocks': updated}

    def update_flow_and_breaks(self, target_block_ids, **kwargs):
        raw = self._read_working()
        _, by_id = self._index_blocks(raw)
        root = load_doc_root(raw)
        targets = self._resolve_targets(root, by_id, target_block_ids)
        updated = apply_flow_and_breaks(targets, **kwargs)
        self._write_working(save_doc_root(raw, root))
        return {'updated_blocks': updated}

    def adjust_answer_spaces(self, target_block_ids, **kwargs):
        raw = self._read_working()
        _, by_id = self._index_blocks(raw)
        root = load_doc_root(raw)
        targets = self._resolve_targets(root, by_id, target_block_ids)
        updated = apply_answer_spaces(targets, **kwargs)
        self._write_working(save_doc_root(raw, root))
        return {'updated_blocks': updated}

    def update_table_and_margin_box(self, target_block_id, *, col_widths_pct=None, row_height_pt=None,
                                    anchor_offset_x_mm=None, anchor_offset_y_mm=None):
        raw = self._read_working()
        _, by_id = self._index_blocks(raw)
        root = load_doc_root(raw)
        _, _, el = self._resolve_targets(root, by_id, [target_block_id], allow_table=True)[0]
        changed = []
        if col_widths_pct is not None or row_height_pt is not None:
            if el.tag != qn('w:tbl'):
                raise ValueError(f'块 {target_block_id} 不是表格，无法修改列宽或行高')
            changed.extend(update_table_element(el, root, col_widths_pct=col_widths_pct, row_height_pt=row_height_pt))
        if anchor_offset_x_mm is not None or anchor_offset_y_mm is not None:
            changed.extend(update_anchor_offsets(el, anchor_offset_x_mm=anchor_offset_x_mm, anchor_offset_y_mm=anchor_offset_y_mm))
        if not changed:
            raise ValueError('请至少指定一项表格或浮动框参数')
        self._write_working(save_doc_root(raw, root))
        return {'updated_block': target_block_id, 'changed': changed}

    def commit_layout_candidate(self, summary=''):
        return validate_and_commit(self.ws, summary)
