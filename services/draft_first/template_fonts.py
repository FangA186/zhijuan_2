"""Preserve source font identities; never substitute a host-specific font."""
from io import BytesIO
from zipfile import ZipFile, ZIP_DEFLATED
from lxml import etree as ET

VERSION = 'source-font-names-v3'
W = '{http://schemas.openxmlformats.org/wordprocessingml/2006/main}'


def apply_font_profile(data):
    """Resolve converter fallback lists to their first declared face only.

    Font tables, themes, embedded resources and all unrelated styles survive.
    Availability belongs to PDF rendering, not editable Word generation.
    """
    output = BytesIO()
    with ZipFile(BytesIO(data)) as source, ZipFile(output, 'w', ZIP_DEFLATED) as target:
        for entry in source.infolist():
            raw = source.read(entry.filename)
            if entry.filename.startswith('word/') and entry.filename.endswith('.xml'):
                root = ET.fromstring(raw)
                changed = False
                for fonts in root.iter(W + 'rFonts'):
                    for script in ('ascii', 'hAnsi', 'eastAsia', 'cs'):
                        value = fonts.get(W + script, '')
                        if ';' in value:
                            fonts.set(W + script, value.split(';')[0].strip())
                            changed = True
                if changed:
                    raw = ET.tostring(root, encoding='UTF-8', xml_declaration=True, standalone=True)
            target.writestr(entry, raw)
    return output.getvalue()
