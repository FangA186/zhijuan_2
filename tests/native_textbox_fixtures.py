"""Synthetic static alternatives; no source exam prose."""
from io import BytesIO
from zipfile import ZipFile, ZIP_DEFLATED
from lxml import etree as ET
from tests.test_native_public_renderer import source
from services.reference_layout.native_model import q
from services.reference_layout.native_textbox_policy import MC, V, WPS, WP, A


def textbox_source(*, holder_text='OLD_OUTER', paired=True):
    base = source('temporary')
    ns = f'xmlns:w="{q("p")[1:].split("}")[0]}" xmlns:mc="{MC}" xmlns:v="{V}" xmlns:wps="{WPS}" xmlns:wp="{WP}" xmlns:a="{A}"'
    inner = '<w:p><w:r><w:t>OLD_PRIVATE_LABEL</w:t></w:r></w:p>'
    vml = ('<w:pict><v:shape type="#_x0000_t202" style="position:absolute;margin-left:10pt;margin-top:20pt;'
        'width:100pt;height:40pt;mso-position-horizontal-relative:margin;mso-position-vertical-relative:text">'
        '<v:textbox><w:txbxContent>'+inner+'</w:txbxContent></v:textbox></v:shape></w:pict>')
    choice = ('<w:drawing><wp:anchor><wp:positionH relativeFrom="margin"><wp:posOffset>127000</wp:posOffset>'
        '</wp:positionH><wp:positionV relativeFrom="paragraph"><wp:posOffset>254000</wp:posOffset>'
        '</wp:positionV><wp:extent cx="1270000" cy="508000"/><a:graphic><a:graphicData uri="'+WPS+'">'
        '<wps:wsp><wps:txbx><w:txbxContent>'+inner+'</w:txbxContent></wps:txbx></wps:wsp>'
        '</a:graphicData></a:graphic></wp:anchor></w:drawing>')
    content = ('<mc:AlternateContent><mc:Choice Requires="wps">'+choice+'</mc:Choice><mc:Fallback>'+vml+
               '</mc:Fallback></mc:AlternateContent>') if paired else vml
    node = ET.fromstring(f'<w:p {ns}>'+('<w:r><w:t>'+holder_text+'</w:t></w:r>' if holder_text else '')+
                         '<w:r>'+content+'</w:r></w:p>')
    with ZipFile(BytesIO(base)) as archive:
        entries = {name: archive.read(name) for name in archive.namelist()}
    root = ET.fromstring(entries['word/document.xml'])
    body = root.find(q('body')); body.replace(body[0], node)
    return repackage(entries, root)


def repackage(entries, root):
    entries['word/document.xml'] = ET.tostring(root)
    output = BytesIO()
    with ZipFile(output, 'w', ZIP_DEFLATED) as archive:
        for name, data in entries.items(): archive.writestr(name, data)
    return output.getvalue()


def mutate(raw, change):
    with ZipFile(BytesIO(raw)) as archive: entries = {name: archive.read(name) for name in archive.namelist()}
    root = ET.fromstring(entries['word/document.xml']); change(root)
    return repackage(entries, root)
