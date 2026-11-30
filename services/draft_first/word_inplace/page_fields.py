"""Rewrite hard-coded footer page totals into WPS/Word compatible nested NUMPAGES fields."""
import re
from copy import deepcopy
from hashlib import sha256
from lxml import etree as ET

W = 'http://schemas.openxmlformats.org/wordprocessingml/2006/main'
XML_SPACE = '{http://www.w3.org/XML/1998/namespace}space'
TOTAL = re.compile(r'^(.*?共\s*)(\d+)(\s*页.*)$')
DIGITS = re.compile(r'^\s*(\d+)\s*$')
INNER = ' NUMPAGES '
SUFFIX = ' *2 '


def _qn(name):
    return '{%s}%s' % (W, name)


def _run(text=None, instruction=None, kind=None, style=None):
    run = ET.Element(_qn('r'))
    if style is not None:
        run.append(deepcopy(style))
    if kind is not None:
        char = ET.SubElement(run, _qn('fldChar'))
        char.set(_qn('fldCharType'), kind)
    if instruction is not None:
        node = ET.SubElement(run, _qn('instrText'))
        node.set(XML_SPACE, 'preserve')
        node.text = instruction
    if text is not None:
        node = ET.SubElement(run, _qn('t'))
        node.set(XML_SPACE, 'preserve')
        node.text = text
    return run


def _total_field(cached, style):
    """Nested field { = { NUMPAGES } *2 } — WPS needs the inner field, not a bare token."""
    return [_run(kind='begin', style=style), _run(instruction=' = ', style=style),
            _run(kind='begin', style=style), _run(instruction=INNER, style=style),
            _run(kind='separate', style=style), _run(text=cached, style=style),
            _run(kind='end', style=style), _run(instruction=SUFFIX, style=style),
            _run(kind='separate', style=style), _run(text=cached, style=style),
            _run(kind='end', style=style)]


def _paragraph_runs(paragraph):
    return [run for run in paragraph.findall(_qn('r')) if run.find(_qn('t')) is not None]


def plan_fields(parts):
    """Return total-page field operations; files without footer totals stay untouched."""
    operations = []
    for name in sorted(parts):
        if not name.startswith('word/footer') or not parts[name].startswith(b'<?xml'):
            continue
        root = ET.fromstring(parts[name])
        for paragraph in root.iter(_qn('p')):
            previous = ''
            for position, run in enumerate(_paragraph_runs(paragraph)):
                text = run.find(_qn('t')).text or ''
                match = TOTAL.match(text)
                if match:
                    operations.append({'part': name, 'paragraph': 0, 'run': position,
                                       'kind': 'inside', 'original_total': match.group(2)})
                elif DIGITS.match(text) and previous.rstrip().endswith('共'):
                    operations.append({'part': name, 'paragraph': 0, 'run': position,
                                       'kind': 'separate', 'original_total': DIGITS.match(text).group(1)})
                previous = text
    return operations


def apply_fields(parts, operations):
    """Apply exactly the planned replacements; output stays deterministic and auditable."""
    planned = {}
    for item in operations:
        planned.setdefault(item['part'], []).append(item)
    output = dict(parts)
    for name, expected in planned.items():
        if not parts[name].startswith(b'<?xml'):
            raise ValueError('页脚部件不是XML：' + name)
        root = ET.fromstring(parts[name])
        seen = 0
        for paragraph in root.iter(_qn('p')):
            previous = ''
            for run in list(_paragraph_runs(paragraph)):
                text = run.find(_qn('t')).text or ''
                style = run.find(_qn('rPr'))
                match = TOTAL.match(text)
                index = list(paragraph).index(run)
                if match:
                    replacement = ([_run(text=match.group(1), style=style)]
                                   + _total_field(match.group(2), style)
                                   + [_run(text=match.group(3), style=style)])
                    paragraph.remove(run)
                    for offset, node in enumerate(replacement):
                        paragraph.insert(index + offset, node)
                    seen += 1
                    text = match.group(1) + match.group(2) + match.group(3)
                else:
                    digits = DIGITS.match(text)
                    if digits and previous.rstrip().endswith('共'):
                        replacement = _total_field(digits.group(1), style)
                        paragraph.remove(run)
                        for offset, node in enumerate(replacement):
                            paragraph.insert(index + offset, node)
                        seen += 1
                        text = previous + digits.group(1) + '页'
                previous = text
        if seen != len(expected):
            raise ValueError('页脚共页数计划与源文件不一致：' + name)
        output[name] = ET.tostring(root, encoding='UTF-8', xml_declaration=True, standalone=True)
    return output


def expected_hashes(output):
    return {name: sha256(data).hexdigest() for name, data in output.items()}
