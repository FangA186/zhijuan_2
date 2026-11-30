"""Check actual used Word font faces before strict server-side PDF rendering."""
from io import BytesIO
from pathlib import Path
from zipfile import ZipFile
import os
import shutil
import subprocess
from docx import Document
from docx.oxml.ns import qn
from lxml import etree


class MissingRenderFonts(ValueError):
    """Editable Word remains usable; exact server rendering is unavailable."""


def _fonts(element):
    node = element.find(qn('w:rPr')) if element is not None else None
    fonts = node.find(qn('w:rFonts')) if node is not None else None
    return dict(fonts.attrib) if fonts is not None else {}


def required_faces(data):
    document = Document(BytesIO(data))
    styles = {s.style_id: s for s in document.styles}
    defaults = document.styles.element.find(qn('w:docDefaults'))
    default_run = defaults.find(qn('w:rPrDefault')) if defaults is not None else None
    base = _fonts(default_run)
    theme = {}
    with ZipFile(BytesIO(data)) as package:
        if 'word/theme/theme1.xml' in package.namelist():
            root = etree.fromstring(package.read('word/theme/theme1.xml'))
            ns = {'a': 'http://schemas.openxmlformats.org/drawingml/2006/main'}
            for role in ('major', 'minor'):
                for script, tag in [('Ascii', 'latin'), ('HAnsi', 'latin'), ('EastAsia', 'ea')]:
                    match = root.find('.//a:'+role+'Font/a:'+tag, ns)
                    face = match.get('typeface') if match is not None else None
                    if not face and script == 'EastAsia':
                        match = root.find('.//a:'+role+'Font/a:font[@script="Hans"]', ns)
                        face = match.get('typeface') if match is not None else None
                    if face:
                        theme[role+script] = face
    def inherited(style_id):
        chain, seen = [], set()
        style = styles.get(style_id)
        while style is not None and style.style_id not in seen:
            seen.add(style.style_id); chain.append(style.element); style = style.base_style
        result = dict(base)
        for element in reversed(chain):
            result.update(_fonts(element))
        return result
    normal = document.styles['Normal'].style_id
    faces = set()
    # Include headers/footers but never unused fontTable/styles declarations.
    parts = [document.part] + [rel.target_part for rel in document.part.rels.values()
                              if not rel.is_external and rel.reltype.endswith(('/header', '/footer'))]
    for part in parts:
        for paragraph in part.element.iter(qn('w:p')):
            style_nodes = paragraph.xpath('./w:pPr/w:pStyle/@w:val')
            para_fonts = inherited(style_nodes[0] if style_nodes else normal)
            for run in paragraph.findall(qn('w:r')):
                text = ''.join(run.xpath('.//w:t/text()'))
                if not text.strip():
                    continue
                fonts = dict(para_fonts)
                run_styles = run.xpath('./w:rPr/w:rStyle/@w:val')
                if run_styles:
                    fonts.update(inherited(run_styles[0]))
                fonts.update(_fonts(run))
                scripts = set()
                if any('\u2e80' <= c <= '\uffef' for c in text):
                    scripts.add('eastAsia')
                if any(c.isalnum() and ord(c) < 0x2e80 for c in text):
                    scripts.add('ascii')
                for script in scripts:
                    face = fonts.get(qn('w:'+script))
                    if not face:
                        face = theme.get(fonts.get(qn('w:'+script+'Theme')))
                    if face:
                        faces.add(face.split(';')[0].strip())
    return sorted(faces)


def missing_render_fonts(data, env):
    executable = os.getenv('ZHIJUAN_FC_MATCH_PATH') or shutil.which('fc-match')
    if not executable:
        poppler = shutil.which('pdftoppm')
        candidate = Path(poppler).resolve().parent / 'fc-match' if poppler else None
        if candidate and candidate.is_file():
            executable = str(candidate)
    if not executable:
        raise MissingRenderFonts('服务器缺少字体核验工具 fc-match；Word 保留原字体，PDF 暂不可用')
    missing = []
    for face in required_faces(data):
        # fc-match accepts a Fontconfig pattern; a hyphen otherwise starts a size range.
        literal = ''.join(chr(92) + c if c in ':,-' + chr(92) else c for c in face)
        result = subprocess.run([executable, '-f', '%{family}\n', literal], env=env,
                                capture_output=True, text=True, timeout=15, check=True)
        matched = {n.strip().casefold() for n in result.stdout.strip().split(',')}
        if face.casefold() not in matched:
            missing.append(face)
    return missing


def assert_render_fonts(data, env):
    missing = missing_render_fonts(data, env)
    if missing:
        raise MissingRenderFonts('服务器缺少原字体：' + '、'.join(missing) +
                                 '。Word 已保留字体声明；请配置服务端字库后重试 PDF，未自动替换字体。')


def fallback_warnings(data, env):
    try:
        missing = missing_render_fonts(data, env)
    except (ValueError, OSError, subprocess.SubprocessError):
        return ['字体匹配未能核对；PDF由转换器使用可用字体渲染，请核对实际版面。']
    if missing:
        return ['原字体未找到：' + '、'.join(missing) + '。PDF已允许使用可用字体替代，请核对字形与分页。']
    return []
