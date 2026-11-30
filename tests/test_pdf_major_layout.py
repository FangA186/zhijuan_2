from io import BytesIO
import pytest
from PIL import Image, ImageDraw
from services.draft_first.pdf_major_layout import profile_from_pdf


def source(widths):
    stream = BytesIO()
    pages = []
    for width in widths:
        image = Image.new('RGB',(width,500),'white')
        draw = ImageDraw.Draw(image)
        for y in range(50,460,16):
            for x in (50, width//2+12):
                draw.rectangle((x,y,x+width//2-60,y+2),fill='black')
        pages.append(image)
    pages[0].save(stream,format='PDF',resolution=72,save_all=True,append_images=pages[1:])
    return stream.getvalue()


def test_page_size_and_two_columns_come_from_reference():
    prefs = profile_from_pdf(source([700,700]), {'sha256':'fixture'})
    section = prefs['layout_profile']['sections'][0]
    assert section['native_columns'] == 2
    assert section['page_size_mm']['width'] == pytest.approx(700*25.4/72)
    assert prefs['layout_profile']['source'] == {'sha256':'fixture'}


def test_mixed_page_sizes_are_not_relabelled_as_uniform():
    with pytest.raises(ValueError,match='各页'):
        profile_from_pdf(source([700,730]), {})


def test_editable_exam_keeps_all_nodes_and_moves_only_blank_placeholders():
    from docx import Document
    from services.draft_first.node_bookmarks import assert_node_coverage
    from services.draft_first.pdf_exam_body import render_exam_nodes
    doc=Document()
    def node(key,kind,parent,text,number=None):
        return dict(node_id=key,kind=kind,parent_id=parent,text=text,number_label=number,order=0)
    nodes=[node('q','question',None,'选择正确的一项（ ）','1'),
           node('o','option','q','短选项','A'),node('a','answer_space','q','________'),
           node('q2','question',None,'解释词语','2'),node('b','answer_space','q2','苟得：________')]
    render_exam_nodes(doc,{'nodes':nodes},{},{},None)
    assert_node_coverage(doc,{'nodes':nodes})
    text=[p.text for p in doc.paragraphs]
    assert '________' not in text and '苟得：________' in text


def test_new_scan_word_theme_declares_actual_role_faces():
    from docx import Document
    from zipfile import ZipFile
    from lxml import etree
    from services.draft_first.pdf_exam_fonts import declare_exam_fonts,FACES,W
    buf=BytesIO(); Document().save(buf)
    with ZipFile(BytesIO(declare_exam_fonts(buf.getvalue()))) as pkg:
        table=etree.fromstring(pkg.read('word/fontTable.xml'))
        assert [font.get(W+'name') for font in table]==list(FACES)
        assert pkg.read('word/stylesWithEffects.xml')==pkg.read('word/styles.xml')
