"""Display-width capacity for frozen text frames; mirrors the physical row renderer.

CJK glyphs advance a full em, Latin about 0.55 em and spaces 0.32 em, the same
factors the absolute-frame renderer uses. The budget exists so a generation
attempt is repaired before a whole paper is rejected at the final PDF gate.
"""

import unicodedata

WIDTH_SAFETY = 0.97


def _is_wide(char):
    return unicodedata.east_asian_width(char) in 'WF'


def display_units(text):
    """Half-width units: a CJK glyph is two, a Latin letter or digit is one."""
    return sum(2 if _is_wide(char) else 1 for char in str(text) if char not in '\r\n')


def advance_pt(text, font_size_pt):
    total = 0.0
    for char in str(text):
        if char in '\r':
            continue
        if char == '\n':
            continue
        if _is_wide(char):
            total += font_size_pt
        elif char.isspace():
            total += font_size_pt * 0.32
        else:
            total += font_size_pt * 0.55
    return total


def line_count(text, width_pt, font_size_pt):
    width = max(1.0, float(width_pt) * WIDTH_SAFETY)
    lines, current = 1, 0.0
    for char in str(text):
        if char == '\r':
            continue
        if char == '\n':
            lines, current = lines + 1, 0.0
            continue
        advance = (font_size_pt if _is_wide(char) else
                   font_size_pt * (0.32 if char.isspace() else 0.55))
        if current and current + advance > width:
            lines, current = lines + 1, 0.0
        current += advance
    return lines


def fits_box(text, width_pt, height_pt, font_size_pt, line_height_pt):
    if not all(isinstance(value, (int, float)) and value > 0
               for value in (width_pt, height_pt, font_size_pt, line_height_pt)):
        return True
    return line_count(text, width_pt, font_size_pt) * line_height_pt <= height_pt + .02


def fits_frame(text, frame):
    if not isinstance(text, str) or not isinstance(frame, dict):
        return True
    return fits_box(text, frame.get('width_pt'), frame.get('height_pt'),
                    frame.get('font_size_pt'), frame.get('line_height_pt'))


def frame_budget(frame):
    """One-line budget in CJK-equivalent units, for author feedback."""
    width, font = frame.get('width_pt'), frame.get('font_size_pt')
    if not isinstance(width, (int, float)) or not isinstance(font, (int, float)) or font <= 0:
        return None
    return int(width * WIDTH_SAFETY / font)
