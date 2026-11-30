"""One explicit exact-line grid; union overlaps without filling missing rows."""
import math

GRID_TOLERANCE_PT = 0.1


def grid_lineboxes(rectangles, line_height):
    if not isinstance(line_height, (int, float)) or not math.isfinite(line_height) or line_height < 1:
        return {'reason': 'EXACT_LINE_HEIGHT_UNAVAILABLE'}
    # Annotation enumeration is unordered; one canonical top row fixes the phase.
    origin = max(rect[3] for rect in rectangles)
    covered, ranges = set(), []
    for rect in rectangles:
        top, bottom = (origin - rect[3]) / line_height, (origin - rect[1]) / line_height
        start, stop = round(top), round(bottom)
        if (abs(top - start) * line_height > GRID_TOLERANCE_PT
                or abs(bottom - stop) * line_height > GRID_TOLERANCE_PT
                or abs(start) > 5000 or stop <= start or abs(stop) > 5000):
            return {'reason': 'RECTANGLE_OFF_EXACT_LINE_GRID'}
        cells = set(range(start, stop)); covered.update(cells); ranges.append((rect, cells))
    if covered != set(range(min(covered), max(covered) + 1)):
        return {'reason': 'EXACT_LINE_GRID_HAS_MISSING_ROWS'}
    lines = []
    for row in sorted(covered):
        rects = [rect for rect, cells in ranges if row in cells]
        lines.append([min(r[0] for r in rects), origin - (row + 1) * line_height,
                      max(r[2] for r in rects), origin - row * line_height])
    return {'line_count': len(covered), 'line_height_pt': line_height,
            'linebox_height_pt': len(covered) * line_height, 'rectangles': lines}
