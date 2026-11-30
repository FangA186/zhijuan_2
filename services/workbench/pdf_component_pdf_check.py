"""Check actual visible PDF glyphs in each fixed frame, not estimated line heights."""
import pypdfium2 as pdfium
import pypdfium2.raw as pdfium_c
from .reference_layout_pdf_check import PAGE_SIZE_TOLERANCE_PT


def verify_component_pdf(pdf,pages,texts):
    failures=[];details=[]
    with pdfium.PdfDocument(pdf) as document:
        if len(document)!=len(pages):return [{'code':'PDF_COMPONENT_PAGE_COUNT','actual':len(document),'expected':len(pages)}],[]
        for page_meta,page in zip(pages,document,strict=True):
            size=page_meta['page_size_pt'];w,h=page.get_size()
            if max(abs(w-size['width']),abs(h-size['height']))>PAGE_SIZE_TOLERANCE_PT:failures.append({'code':'PDF_COMPONENT_PAGE_SIZE','page':page_meta['page']})
            text=page.get_textpage();glyphs=[]
            try:
                for i in range(text.count_chars()):
                    char=text.get_text_range(i,1)
                    if not char.strip():continue
                    if len(char)!=1 or char=='\ufffd':failures.append({'code':'PDF_COMPONENT_INVALID_GLYPH','page':page_meta['page']});continue
                    x0,y0,x1,y1=text.get_charbox(i)
                    if x1<=x0 or y1<=y0:failures.append({'code':'PDF_COMPONENT_EMPTY_GLYPH','page':page_meta['page']});continue
                    glyphs.append((char,(x0,h-y1,x1,h-y0),pdfium_c.FPDFText_GetFontSize(text,i)))
            finally:text.close()
            owners={};used=set()
            for row in [r for r in texts if r['page']==page_meta['page']]:
                b=row['bbox'];selected=[]
                for i,(char,rect,font_size) in enumerate(glyphs):
                    x=(rect[0]+rect[2])/2;y=(rect[1]+rect[3])/2
                    if b['x']-.5<=x<=b['x']+b['width']+.5 and b['y']-.5<=y<=b['y']+b['height']+.5:
                        if i in used:failures.append({'code':'PDF_COMPONENT_GLYPH_OWNER_AMBIGUOUS','component':row['id']})
                        used.add(i);selected.append((char,rect))
                        if abs(font_size-row['style']['font_size_pt'])>.1:failures.append({'code':'PDF_COMPONENT_FONT_SIZE_CHANGED','component':row['id']})
                        if rect[0]<b['x']-1 or rect[1]<b['y']-1 or rect[2]>b['x']+b['width']+1 or rect[3]>b['y']+b['height']+1:
                            failures.append({'code':'PDF_COMPONENT_INK_OUTSIDE_FRAME','component':row['id']})
                # PDF font-substitution runs may serialize a middle dot after
                # the following CJK run. Compare the actual visual reading order.
                line_height=row['style']['line_height_pt']
                selected.sort(key=lambda item:(int(max(0,((item[1][1]+item[1][3])/2-b['y']))/line_height),item[1][0]))
                expected=''.join(row['text'].split());actual=''.join(c for c,_ in selected)
                if expected!=actual:failures.append({'code':'PDF_COMPONENT_TEXT_MISSING_OR_CHANGED','component':row['id']})
                details.append({'id':row['id'],'page':row['page'],'visible_characters':len(actual),'expected_characters':len(expected)})
            if len(used)!=len(glyphs):failures.append({'code':'PDF_COMPONENT_UNOWNED_TEXT','page':page_meta['page']})
    return failures,details
