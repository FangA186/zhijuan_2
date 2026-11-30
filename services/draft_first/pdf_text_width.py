"""Work around LibreOffice dropping line-end CJK punctuation in legacy balanced-width mode."""
from io import BytesIO
from zipfile import ZipFile

from lxml import etree as ET


def without_balanced_width(docx):
    w = '{http://schemas.openxmlformats.org/wordprocessingml/2006/main}'
    part = 'word/settings.xml'
    with ZipFile(BytesIO(docx)) as package:
        if part not in package.namelist():
            return None
        root = ET.fromstring(package.read(part))
        flag = root.find(w + 'compat/' + w + 'balanceSingleByteDoubleByteWidth')
        if flag is None or flag.get(w + 'val') in {'0', 'false', 'off'}:
            return None
        flag.getparent().remove(flag)
        buffer = BytesIO()
        with ZipFile(buffer, 'w') as copy:
            for entry in package.infolist():
                copy.writestr(entry, ET.tostring(root, encoding='utf-8') if entry.filename == part
                              else package.read(entry.filename))
    return buffer.getvalue()
