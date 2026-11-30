"""Measure rendered pages, glyph bounds, embedded fonts and image objects."""
from collections import Counter
import hashlib
from pathlib import Path

import pypdfium2 as pdfium
from pypdf import PdfReader


def inventory(path, page_limit=None, layout=None):
    reader = PdfReader(path)
    document = pdfium.PdfDocument(str(path))
    pages = []
    for index in range(min(len(document), page_limit or len(document))):
        page = document[index]
        width, height = page.get_size()
        text = page.get_textpage()
        outside, edge, column_sequence = [], [], []
        column_counts = Counter()
        divider = (width + layout['left_pt'] - layout['right_pt']) / 2 if layout else width / 2
        # PDFium character boxes describe actual glyph bounds, not estimated line widths.
        for char in range(text.count_chars()):
            glyph = text.get_text_range(char, 1)
            if not glyph.strip():
                continue
            box = list(text.get_charbox(char))
            record = {'char_index': char, 'text': glyph, 'bbox': box}
            in_body = not layout or (box[0] >= layout['left_pt'] and box[2] <= width-layout['right_pt']
                                     and box[1] >= layout['bottom_pt'] and box[3] <= height-layout['top_pt'])
            if in_body:
                column = 'left' if (box[0] + box[2]) / 2 < divider else 'right'
                column_counts[column] += 1
                if not column_sequence or column_sequence[-1] != column:
                    column_sequence.append(column)
            if box[0] < -0.5 or box[1] < -0.5 or box[2] > width + 0.5 or box[3] > height + 0.5:
                outside.append(record)
            elif min(box[0], box[1], width - box[2], height - box[3]) < 5:
                edge.append(record)
        objects, images = Counter(), []
        for obj in page.get_objects(max_depth=8):
            objects[str(obj.type)] += 1
            if obj.type == 3:
                box = list(obj.get_bounds())
                images.append({'bbox': box,
                               'page_area_fraction': abs((box[2]-box[0])*(box[3]-box[1]))/(width*height)})
        resources = reader.pages[index].get('/Resources', {})
        resources = resources.get_object() if hasattr(resources, 'get_object') else resources
        fonts = []
        font_resources = resources.get('/Font', {})
        font_resources = font_resources.get_object() if hasattr(font_resources, 'get_object') else font_resources
        for name, reference in font_resources.items():
            font = reference.get_object()
            fonts.append({'resource': str(name), 'base_font': str(font.get('/BaseFont', '')),
                          'subtype': str(font.get('/Subtype', ''))})
        extracted = text.get_text_range()
        body_images = [i for i in images if not layout or (
            i['bbox'][2] > layout['left_pt'] and i['bbox'][0] < width-layout['right_pt']
            and i['bbox'][3] > layout['bottom_pt'] and i['bbox'][1] < height-layout['top_pt'])]
        pages.append({'page': index + 1, 'width_pt': width, 'height_pt': height,
                      'rotation': page.get_rotation(), 'fonts': fonts,
                      'characters': text.count_chars(), 'text_sha256': hashlib.sha256(extracted.encode()).hexdigest(),
                      'body_column_divider_pt': divider, 'body_column_glyph_counts': dict(column_counts),
                      'extraction_column_run_sequence': column_sequence,
                      'body_glyph_count': sum(column_counts.values()), 'body_image_count': len(body_images),
                      'blank_body_candidate': sum(column_counts.values()) < 8 and not body_images,
                      'glyphs_outside_page': outside, 'glyphs_near_edge_5pt': edge,
                      'object_type_counts': dict(objects), 'images': images,
                      'whole_page_image_candidates': [i for i in images if i['page_area_fraction'] > 0.8]})
        text.close()
        page.close()
    document.close()
    return {'path': str(path), 'file_sha256': hashlib.sha256(Path(path).read_bytes()).hexdigest(),
            'whole_pdf_pages': len(reader.pages), 'measured_pages': len(pages), 'pages': pages,
            'limitations': ['No assertion of no overlap from glyph bounds alone.',
                           'Text order, clipping by nested graphics state and semantic completeness require visual review.',
                           'Image objects do not prove original pinyin text is editable.']}
