"""Pydantic models and helpers for Step-1 multi-paper list groups."""
from typing import Any, Literal
from pydantic import BaseModel, ConfigDict, Field

PaperListMode = Literal['single', 'parallel', 'unit_series']


class PaperListGroupInput(BaseModel):
    model_config = ConfigDict(extra='forbid')
    mode: PaperListMode = 'single'
    paper_count: int | None = Field(default=None, ge=1, le=50)
    title: str | None = Field(default=None, max_length=120)
    material_id: str | None = Field(default=None, max_length=120)
    whole_book: bool = False
    reset_form: bool = False
    curriculum_selection: dict[str, Any] | None = None
    unit_node_ids: list[str] = Field(default_factory=list, max_length=500)
    unit_summaries: list[dict[str, Any]] = Field(default_factory=list, max_length=500)
    reference_file: dict[str, Any] | None = None
    attachments: list[dict[str, Any]] = Field(default_factory=list, max_length=30)
    prompt_text: str = Field(default='', max_length=6000)
    group_settings: dict[str, Any] = Field(default_factory=dict)


class BulkPaperListGroupsRequest(BaseModel):
    model_config = ConfigDict(extra='forbid')
    groups: list[PaperListGroupInput] = Field(min_length=1, max_length=20)


class PaperListDraftRequest(BaseModel):
    model_config = ConfigDict(extra='forbid')
    draft: dict[str, Any] | None = None


def _flatten_units(selection: dict | None) -> list[dict]:
    if not isinstance(selection, dict):
        return []
    out = []
    for book in selection.get('textbooks') or []:
        for unit in book.get('selected_units') or []:
            if unit.get('selection') == 'partial' and unit.get('children'):
                for ch in unit['children']:
                    nid = str(ch.get('node_id') or '').strip()
                    if nid:
                        out.append({'node_id': nid, 'title': str(ch.get('title') or nid).strip()})
            else:
                nid = str(unit.get('node_id') or '').strip()
                if nid:
                    out.append({'node_id': nid, 'title': str(unit.get('title') or nid).strip()})
    return out


def _selection_from_material(material_id: str, raw_ids: list[str] | None, curriculum=None) -> dict:
    from services.curriculum import curriculum_service
    from services.curriculum.selection import resolve_selection
    repo = curriculum.repo if curriculum is not None else curriculum_service.repo
    tree = repo.get_chapter_tree(material_id) or []
    ids = [str(x).strip() for x in (raw_ids or []) if str(x).strip()] or [
        str(n['id']) for n in tree if isinstance(n, dict) and n.get('id')
    ]
    return resolve_selection([{'material_id': material_id, 'node_ids': ids}], repository=repo)


def resolve_group_payload(raw: dict, *, curriculum=None) -> dict:
    mode = raw.get('mode') or 'single'
    sel = raw.get('curriculum_selection')
    if sel is None and raw.get('material_id'):
        sel = _selection_from_material(str(raw['material_id']).strip(), raw.get('unit_node_ids'), curriculum)
    books = (sel.get('textbooks') or []) if isinstance(sel, dict) else []
    ref = raw.get('reference_file')
    atts = list(raw.get('attachments') or [])
    prompt = str(raw.get('prompt_text') or '').strip()
    if not books and not ref and not atts and not prompt:
        raise ValueError('请先选择教材、参考卷或填写命题要求')

    all_units = _flatten_units(sel)
    unit_map = {u['node_id']: u for u in all_units}
    explicit_ids = [str(u).strip() for u in (raw.get('unit_node_ids') or []) if str(u).strip()]
    explicit_sums = [u for u in (raw.get('unit_summaries') or []) if isinstance(u, dict) and u.get('node_id')]

    if mode == 'single':
        paper_count = 1
        unit_node_ids = explicit_ids or [u['node_id'] for u in all_units]
        unit_summaries = explicit_sums or [unit_map[u] for u in unit_node_ids if u in unit_map]
    elif mode == 'parallel':
        cnt = raw.get('paper_count')
        paper_count = 2 if cnt is None else int(cnt)
        if paper_count < 2:
            raise ValueError('平行卷数量至少为 2 张')
        unit_node_ids = explicit_ids or [u['node_id'] for u in all_units]
        unit_summaries = explicit_sums or [unit_map[u] for u in unit_node_ids if u in unit_map]
    else:
        if not books:
            raise ValueError('分单元出卷请先选择教材及章节范围')
        if explicit_sums:
            unit_summaries = explicit_sums
            unit_node_ids = [str(u['node_id']) for u in unit_summaries]
        elif explicit_ids:
            unit_node_ids = explicit_ids
            unit_summaries = [unit_map.get(nid, {'node_id': nid, 'title': nid}) for nid in explicit_ids]
        else:
            unit_summaries = all_units
            unit_node_ids = [u['node_id'] for u in all_units]
        paper_count = len(unit_summaries)
        if paper_count < 1:
            raise ValueError('分单元出卷请至少勾选 1 个单元')

    default_title = (
        (books[0].get('title') if books else None)
        or (ref.get('name') if isinstance(ref, dict) else None)
        or '自定义试卷'
    )
    title = (str(raw.get('title') or '').strip() or str(default_title).strip())[:120]
    return {
        'mode': mode,
        'paper_count': paper_count,
        'title': title,
        'curriculum_selection': sel,
        'unit_node_ids': unit_node_ids,
        'unit_summaries': unit_summaries,
        'reference_file': ref,
        'attachments': atts,
        'prompt_text': prompt,
        'group_settings': dict(raw.get('group_settings') or {}),
    }
