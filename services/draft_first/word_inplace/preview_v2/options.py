"""Option-row evidence and same-line layout from one template question slot."""
import re

from ..inventory import own_text

LABEL = re.compile(r'[A-H][．.、)）]')
STEM_MARK = re.compile(r'^\s*\d{1,2}([．.、])')


def detect(paragraphs):
    """Return how the source slot arranges its options, without copying source text."""
    widths, suffix = [], None
    for paragraph in paragraphs:
        text = own_text(paragraph)
        labels = LABEL.findall(text)
        if labels:
            widths.append(len(labels))
        if suffix is None:
            found = STEM_MARK.match(text)
            if found:
                suffix = found.group(1)
    if not widths:
        return {'mode': 'adaptive', 'columns': None, 'suffix': suffix}
    widest = max(widths)
    mode = 'row' if widest >= 2 else 'vertical'
    return {'mode': mode, 'columns': widest if mode == 'row' else None, 'suffix': suffix}


def apply(document, layout, option_style):
    """Set the per-question option evidence the shared renderer already understands."""
    document._reference_option_columns = None
    document._reference_adaptive_options = False
    document._reference_option_widths = ()
    document._reference_option_style = None
    if layout['mode'] == 'row':
        # Keep the template's same-row group; longer new text wraps inside its cell.
        document._reference_option_columns = layout['columns']
        document._reference_option_style = option_style
    elif layout['mode'] == 'adaptive':
        document._reference_adaptive_options = True
        document._reference_option_widths = (4, 2, 1)
        document._reference_option_style = option_style
    document._reference_number_suffix = layout['suffix'] or '.'
