"""Keep adjacent equal-style source runs in one private hyperlink shaping span."""
from lxml import etree as ET
from .native_model import NS, q


def _properties(run):
    properties = run.find('w:rPr', NS)
    return ET.tostring(properties) if properties is not None else None


def merge_equal_style_links(paragraph):
    """Preserve every run; only remove link boundaries absent from source typography.

    Different styles, intervening space runs and non-link content remain barriers.
    The caller still proves identical PDF text, ink, geometry and image counts.
    """
    previous = None
    for node in list(paragraph):
        if node.tag != q('hyperlink') or not len(node):
            previous = None
            continue
        simple = all(run.tag == q('r') and all(
            child.tag in {q('rPr'), q('t')} for child in run) for run in node)
        if not simple:
            previous = None
            continue
        styles = {_properties(run) for run in node}
        if (previous is not None and previous.attrib == node.attrib
                and len(styles) == 1
                and {_properties(run) for run in previous} == styles):
            previous.extend(list(node))
            paragraph.remove(node)
        else:
            previous = node


def contiguous_band_count(rectangles, tolerance=.1):
    """Count exact touching annotation bands without claiming a uniform line pitch."""
    bands = []
    for rect in sorted(rectangles, key=lambda value: -value[3]):
        bottom, top = rect[1], rect[3]
        if top <= bottom:
            return None
        if bands and abs(top - bands[-1][1]) <= tolerance:
            if abs(bottom - bands[-1][0]) > tolerance:
                return None
        else:
            bands.append((bottom, top))
    if len(bands) < 2 or any(abs(left[0] - right[1]) > tolerance
                            for left, right in zip(bands, bands[1:])):
        return None
    heights = [top - bottom for bottom, top in bands]
    if max(heights) > min(heights) * 1.1:
        return None  # A tall merged annotation is not proof of a single line.
    return len(bands)


def clipped_first_band_count(rectangles, tolerance=.1):
    """A short first link box followed by at least two identical full line boxes.

    Some Word table runs have a shorter ascent on the first line. The remaining
    touching boxes establish the pitch independently. A tall merged box, a gap,
    or inconsistent subsequent height cannot prove this geometry.
    """
    bands=sorted({(r[1],r[3]) for r in rectangles},key=lambda b:-b[1])
    if len(bands)<3:return None
    heights=[top-bottom for bottom,top in bands];pitch=heights[1]
    if pitch<=0 or not pitch/2<=heights[0]<pitch-tolerance:return None
    if any(abs(h-pitch)>tolerance for h in heights[1:]):return None
    if any(abs(a[0]-b[1])>tolerance for a,b in zip(bands,bands[1:])):return None
    return len(bands)
