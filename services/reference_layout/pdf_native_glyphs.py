"""Measure native PDF glyph ink and fonts without OCR or a structure/model rerun."""
import ctypes,hashlib,math
import pypdfium2 as pdfium
import pypdfium2.raw as raw


def native_glyph_inventory(pdf):
    pages=[]
    with pdfium.PdfDocument(pdf) as document:
        for number,page in enumerate(document,1):
            text=page.get_textpage();glyphs=[]
            try:
                for i in range(text.count_chars()):
                    char=text.get_text_range(i,1)
                    if not char.strip():continue
                    if len(char)!=1 or char=='\ufffd':raise ValueError('PDF_NATIVE_GLYPH_INVALID')
                    x0,y0,x1,y1=text.get_charbox(i)
                    if x1<=x0 or y1<=y0:raise ValueError('PDF_NATIVE_GLYPH_EMPTY')
                    matrix=raw.FS_MATRIX();raw.FPDFText_GetMatrix(text,i,ctypes.byref(matrix))
                    if abs(matrix.b)>1e-5 or abs(matrix.c)>1e-5 or matrix.a<=0 or matrix.d<=0:
                        raise ValueError('PDF_NATIVE_ROTATED_TEXT_UNSUPPORTED')
                    flags=ctypes.c_int();font=ctypes.create_string_buffer(256)
                    raw.FPDFText_GetFontInfo(text,i,font,256,ctypes.byref(flags))
                    size=raw.FPDFText_GetFontSize(text,i)*matrix.d
                    glyphs.append({'index':i,'text':char,'bbox':{'x':x0,'y':page.get_height()-y1,'width':x1-x0,'height':y1-y0},
                        'font_name':font.value.decode('utf8'),'font_size_pt':size,'baseline_y':page.get_height()-matrix.f,
                        'weight':raw.FPDFText_GetFontWeight(text,i),'font_flags':flags.value})
            finally:text.close()
            pages.append({'page':number,'page_size_pt':{'width':page.get_width(),'height':page.get_height()},'glyphs':glyphs})
    return {'source_pdf_sha256':hashlib.sha256(pdf).hexdigest(),'method':'actual_pdf_glyph_ink_and_text_matrix.v1','pages':pages}
