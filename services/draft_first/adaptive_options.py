"""Option-column fit for horizontal option groups.

A horizontal group keeps its preferred columns only when every option fits on one line
inside its own cell. Any overflow, explicit line break or formula drops the whole group to
a single column (one option per row). We never compromise to a narrower two-column grid:
four options that overflow a four-across row render as four rows.
"""
import re
import unicodedata

from .template_geometry import column_width_twips

# Option label (``A.``), cell insets and a small safety margin, in points.
_CELL_PADDING_PT = 12.0
_LABEL_ADVANCE = 4.0

_LATEX = re.compile(r'(?<!\\)\$\$?')
_FORMULA_GLYPH = re.compile(r'[∠⊥∥√∑∫∏Δ±×÷≈≠≤≥∞]|\\\\[a-zA-Z]{2,}')
_COMBINING = re.compile(r'[\u0300-\u036f]')


def measure_advance(text, size_pt):
    """Best-effort single-line width in points, or ``None`` when width is unreliable.

    Explicit breaks and formulas (LaTeX marks or operator glyphs) cannot be trusted to fit
    one line, so callers must treat ``None`` as "does not fit" and go single-column.
    """
    text = text or ''
    if '\n' in text or '\t' in text:
        return None
    if _LATEX.search(text) or _FORMULA_GLYPH.search(text):
        return None
    advance = 0.0
    for char in text:
        if unicodedata.east_asian_width(char) in {'W', 'F'}:
            advance += 1.0
        elif _COMBINING.match(char):
            continue
        else:
            advance += 0.6
    return advance * size_pt


def option_advance(option, size_pt):
    """Single-line width demand for one option, or ``None`` when it cannot be relied on."""
    advance = measure_advance(option.get('text') or '', size_pt)
    if advance is None:
        return None
    return advance + _LABEL_ADVANCE * size_pt


def fit_columns(document, options, preferred):
    """Return ``preferred`` when every option fits one line in its cell, else ``1``."""
    if not options:
        return 1
    preferred = preferred or 1
    if preferred <= 1:
        return 1
    preferred = min(preferred, len(options))
    profile = getattr(document, '_reference_option_style', {}) or {}
    size = float(profile.get('size_pt') or 12)
    budget = column_width_twips(document) / 20 / preferred - _CELL_PADDING_PT
    if budget <= 0:
        return 1
    for option in options:
        advance = option_advance(option, size)
        if advance is None or advance > budget:
            return 1
    return preferred


def adaptive_preferred(document, options):
    """Widest source-evidence column count usable for this option count."""
    supported = getattr(document, '_reference_option_widths', (4, 2, 1))
    counts = sorted({int(count) for count in supported if int(count) <= len(options)} | {1},
                    reverse=True)
    return counts[0] if counts else 1


def adaptive_columns(document, options):
    """Final column count for mixed source evidence, using the shared fit rule."""
    return fit_columns(document, options, adaptive_preferred(document, options))