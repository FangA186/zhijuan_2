"""Deterministic, offline DOCX external-resource triage.

Only one repair is provably lossless: dropping an external link attribute when
the very same element already carries an embedded image relationship. Everything
else (external-only images, linked OLE objects, fields) is reported as blocked
with its part and target, never fetched, never guessed.
"""
from __future__ import annotations

import io
import re
import zipfile

_RELATIONSHIP = re.compile(r'<Relationship\b[^>]*/>')
_ATTR = re.compile(r'(\w+(?::\w+)?)="([^"]*)"')
_LINK_ATTR = ('r:href', 'r:link')

EXTERNAL_IMAGE = ('/image',)
EXTERNAL_OBJECT = ('/oleObject', '/package', '/externalLink')


def _attributes(tag: str) -> dict[str, str]:
    return {name: value for name, value in _ATTR.findall(tag)}


def _rels_path(part: str) -> str:
    directory, _, name = part.rpartition('/')
    return f'{directory}/_rels/{name}.rels' if directory else f'_rels/{name}.rels'


def _rel_id_from(tag: str) -> str | None:
    attributes = _attributes(tag)
    for name in ('r:id', 'r:embed'):
        if attributes.get(name):
            return attributes[name]
    return None


def _enclosing_tag(xml: str, start: int) -> tuple[int, int] | None:
    left = xml.rfind('<', 0, start)
    right = xml.find('>', start)
    if left < 0 or right < 0:
        return None
    return left, right + 1


def _plan_part(part: str, xml: str, rels: str) -> tuple[str, str, list[dict], list[dict]]:
    actions: list[dict] = []
    blocked: list[dict] = []
    drop_ids: set[str] = set()
    for match in _RELATIONSHIP.finditer(rels):
        tag = match.group(0)
        attributes = _attributes(tag)
        if attributes.get('TargetMode') != 'External':
            continue
        rel_id = attributes.get('Id')
        target = attributes.get('Target', '')
        style = attributes.get('Type', '')
        if not rel_id or not any(suffix in style for suffix in EXTERNAL_IMAGE):
            blocked.append({'part': part, 'rel_id': rel_id, 'target': target,
                            'reason': '不支持的外部对象（仅允许冗余图片链接自动修复）'})
            continue
        for link_attr in _LINK_ATTR:
            for usage in re.finditer(re.escape(f'{link_attr}="{rel_id}"'), xml):
                bounds = _enclosing_tag(xml, usage.start())
                if not bounds:
                    blocked.append({'part': part, 'rel_id': rel_id, 'target': target,
                                    'reason': '无法定位引用该链接的元素'})
                    continue
                element = xml[bounds[0]:bounds[1]]
                embedded_id = _rel_id_from(element)
                embedded_internal = embedded_id and f'Id="{embedded_id}"' in rels and (
                    'TargetMode="External"' not in _relationship_by_id(rels, embedded_id))
                if embedded_internal:
                    drop_ids.add(rel_id)
                    actions.append({'part': part, 'rel_id': rel_id, 'target': target,
                                    'element': element[:80]})
                else:
                    blocked.append({'part': part, 'rel_id': rel_id, 'target': target,
                                    'reason': '该图片只有外部链接，没有可用的嵌入副本'})
    if not actions:
        return xml, rels, actions, blocked
    for rel_id in drop_ids:
        xml = xml.replace(f' r:href="{rel_id}"', '').replace(f' r:link="{rel_id}"', '')
        rels = re.sub(rf'<Relationship\b[^>]*\bId="{re.escape(rel_id)}"[^>]*/>', '', rels)
    return xml, rels, actions, blocked


def _relationship_by_id(rels: str, rel_id: str) -> str:
    for match in _RELATIONSHIP.finditer(rels):
        if f'Id="{rel_id}"' in match.group(0):
            return match.group(0)
    return ''


def repair_external_links(data: bytes) -> tuple[bytes | None, list[dict], list[dict]]:
    """Return (repaired_bytes_or_None, actions, blocked). Never touches the network."""
    with zipfile.ZipFile(io.BytesIO(data)) as archive:
        names = archive.namelist()
        contents = {name: archive.read(name) for name in names}
    actions: list[dict] = []
    blocked: list[dict] = []
    for name in names:
        if not name.endswith('.xml') or name.endswith('.rels') or '/_rels/' in name:
            continue
        rels_name = _rels_path(name)
        if rels_name not in contents:
            continue
        rels = contents[rels_name].decode('utf-8', 'ignore')
        if 'TargetMode="External"' not in rels:
            continue
        xml = contents[name].decode('utf-8', 'ignore')
        new_xml, new_rels, part_actions, part_blocked = _plan_part(name, xml, rels)
        if part_actions:
            contents[name] = new_xml.encode('utf-8')
            contents[rels_name] = new_rels.encode('utf-8')
            actions.extend(part_actions)
        blocked.extend(part_blocked)
    if blocked:
        return None, actions, blocked
    if not actions:
        return data, actions, blocked
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, 'w', zipfile.ZIP_DEFLATED) as archive:
        for name in names:
            archive.writestr(name, contents[name])
    return buffer.getvalue(), actions, blocked


def describe_blocked(blocked: list[dict]) -> str:
    first = blocked[0]
    where = first.get('part') or '文档'
    return f'{where} 含外部链接资源（{first.get("target") or "未标注目标"}）；{first.get("reason")}'
