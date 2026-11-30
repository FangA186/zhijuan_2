"""Scripted offline model action: read sources and fill a real native slide template."""
import shlex
from services.presentations import package


def template_command():
    python, scripts = (shlex.quote(str(x)) for x in (package.PYTHON, package.SKILL/'scripts'))
    # The visible slide title is supplied by the attachment instead of the fake provider.
    edit = """from pathlib import Path
import json
from lxml import etree as E
manifest=json.loads(Path('materials/attachments.json').read_text())
ref=next(x for x in manifest if x['role']=='reference')
rule=next(x for x in manifest if x['role']=='requirements')
assert '标题采用材料原文' in Path(rule['extracted_text']).read_text()
slide=Path('deck/authoring-svg-flat/slide_01.svg')
root=E.fromstring(slide.read_bytes())
t=next(n for n in root.iter() if n.tag.endswith('}text') and n.text)
t.text=Path(ref['extracted_text']).read_text().strip()
slide.write_bytes(E.tostring(root,encoding='UTF-8'))
"""
    return (f'{python} {scripts}/attribution_guard.py && '
            f'{python} {scripts}/pptx_to_svg.py materials/file-03.pptx -o deck --inheritance-mode both --roundtrip >/dev/null && '
            f'{python} -c {shlex.quote(edit)} && '
            f'{python} {scripts}/svg_quality_checker.py deck --roundtrip --json >check.log && '
            f'{python} {scripts}/svg_to_pptx.py deck --roundtrip -o "$PWD/result.pptx" >export.log')
