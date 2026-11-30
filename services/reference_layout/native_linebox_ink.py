"""Conservatively reject glyph ink escaping its uniquely anchored exact line grid."""
import math
import pypdfium2 as pdfium

INK_TOLERANCE_PT = 0.5


def check_glyph_frames(pdf, raw_entries, frames):
    by_page = {}
    for pid, entries in raw_entries.items():
        for page, _, rect in entries: by_page.setdefault(page, []).append((pid, rect))
    document = pdfium.PdfDocument(pdf)
    counts, invalid = {}, {}
    try:
        for index, entries in by_page.items():
            page = document[index]; text = page.get_textpage()
            try:
                for offset in range(text.count_chars()):
                    if not text.get_text_range(offset, 1).strip(): continue
                    glyph = tuple(text.get_charbox(offset))
                    center_x, center_y = (glyph[0] + glyph[2]) / 2, (glyph[1] + glyph[3]) / 2
                    owners = {pid for pid, rect in entries if
                        rect[0] <= center_x <= rect[2] and rect[1] <= center_y <= rect[3]}
                    if not owners:
                        for pid, rect in entries:
                            frame = frames.get(pid, {})
                            height = frame.get('line_height_pt', 0)
                            gap = max(rect[1] - glyph[3], glyph[1] - rect[3], 0)
                            if ('reason' not in frame and height > 0 and gap <= height / 2
                                    and min(rect[2], glyph[2]) > max(rect[0], glyph[0])):
                                invalid[pid] = 'UNANCHORED_NEARBY_GLYPH'
                        continue
                    supported = [pid for pid in owners if pid in frames and 'reason' not in frames[pid]]
                    if len(owners) != 1:
                        for pid in supported: invalid[pid] = 'AMBIGUOUS_GLYPH_ANCHOR'
                        continue
                    for pid in supported:
                        if (not all(math.isfinite(value) for value in glyph) or glyph[2] <= glyph[0]
                                or glyph[3] <= glyph[1]):
                            invalid[pid] = 'INVALID_GLYPH_BOX'; continue
                        matches = [line for line in frames[pid]['rectangles'] if
                            glyph[0] >= line[0] - INK_TOLERANCE_PT and glyph[2] <= line[2] + INK_TOLERANCE_PT and
                            glyph[1] >= line[1] - INK_TOLERANCE_PT and glyph[3] <= line[3] + INK_TOLERANCE_PT]
                        if len(matches) != 1: invalid[pid] = 'GLYPH_OUTSIDE_EXACT_LINE_GRID'
                        else: counts[pid] = counts.get(pid, 0) + 1
            finally:
                text.close(); page.close()
    finally:
        document.close()
    for pid, frame in list(frames.items()):
        if 'reason' in frame: continue
        if pid in invalid or not counts.get(pid):
            frames[pid] = {'reason': invalid.get(pid, 'NO_ANCHORED_GLYPH_INK')}
        else:
            frame['glyph_count_checked'] = counts[pid]
            frame['ink_tolerance_pt'] = INK_TOLERANCE_PT
    return frames
