"""Fit a changed text run into its frozen frame instead of rejecting the whole paper.

The source frame keeps its position and size; only the generated text's font is
reduced, down to a visible floor. Anything below the floor still fails the gate,
because shrinking further would no longer look like the same paper.
"""
from services.reference_layout.native_text_capacity import fits_box

MIN_SCALE = 0.8
STEP = 0.02


def snap_font(font_size_pt):
    """Word stores half-point sizes and PDF reports the same quantised size."""
    return max(0.5, round(float(font_size_pt) * 2) / 2)


def fit_style(text, row):
    """Return a scale in [MIN_SCALE, 1) when the text needs shrinking, else None."""
    style = row.get('style') or {}
    font, line_height = style.get('font_size_pt'), style.get('line_height_pt')
    if not isinstance(font, (int, float)) or not isinstance(line_height, (int, float)):
        return None
    box = row.get('bbox') or {}
    width, height = box.get('width'), box.get('height')
    if not isinstance(width, (int, float)) or not isinstance(height, (int, float)):
        return None
    if fits_box(text, width, height, snap_font(font), line_height):
        return None
    scale = 1.0 - STEP
    while scale >= MIN_SCALE - 1e-9:
        candidate = snap_font(font * scale)
        if candidate < font and fits_box(text, width, height, candidate, line_height * scale):
            return round(scale, 2)
        scale -= STEP
    return None


def scaled_style(row, scale):
    style = dict(row.get('style') or {})
    if isinstance(style.get('font_size_pt'), (int, float)):
        style['font_size_pt'] = snap_font(style['font_size_pt'] * scale)
    if isinstance(style.get('line_height_pt'), (int, float)):
        style['line_height_pt'] = round(style['line_height_pt'] * scale, 2)
    return {**row, 'style': style}
