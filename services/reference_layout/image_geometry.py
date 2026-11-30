"""Pixel-space page splits and answer-line candidates for teacher review."""
from PIL import Image


def gap_split(rows, width, height):
    candidates = []
    for axis, length in ((0, width), (1, height)):
        points = sorted(row["bbox"][axis] + row["bbox"][axis + 2] / 2 for row in rows)
        for count, (left, right) in enumerate(zip(points, points[1:]), 1):
            gap = right-left
            if gap < 0.075 or count < len(points)*0.2 or count > len(points)*0.8:
                continue
            split = (left+right)/2
            if axis == 0:
                left_rows = [row for row in rows if row["bbox"][0]+row["bbox"][2] <= split]
                right_rows = [row for row in rows if row["bbox"][0] >= split]
                crossing = len(rows)-len(left_rows)-len(right_rows)
                if len(left_rows) < 6 or len(right_rows) < 6 or crossing > len(rows)*0.1:
                    continue
                if any(max(row["bbox"][1] for row in side)-min(row["bbox"][1] for row in side) < 0.4
                       for side in (left_rows, right_rows)):
                    continue
            candidates.append((gap, axis, split))
    if not candidates:
        return []
    gap, axis, split = max(candidates)
    if axis == 0:
        cut = int(split*width)
        boxes = ([0, 0, cut, height], [cut, 0, width, height])
    else:
        cut = int((1-split)*height)
        boxes = ([0, 0, width, cut], [0, cut, width, height])
    role = "column" if axis == 0 else "section_boundary"
    return [{"bbox": box, "confidence": min(0.75, 0.45+gap), "axis": axis,
             "role": role} for box in boxes]


def line_candidates(image):
    small = image.convert("L")
    small.thumbnail((1000, 1400))
    binary = small.point(lambda value: 0 if value < 85 else 255)
    width, height = binary.size
    elements = []
    for horizontal in (True, False):
        view = binary if horizontal else binary.transpose(Image.Transpose.ROTATE_90)
        rows, cols = view.size[1], view.size[0]
        pixels = view.load()
        active = [sum(pixels[x, y] == 0 for x in range(cols)) >= cols*0.62
                  for y in range(rows)]
        start = None
        for y in range(rows+1):
            if y < rows and active[y]:
                if start is None:
                    start = y
            elif start is not None:
                if y-start <= 8:
                    top, bottom = start, y-1
                    box = ([0, top*height/rows, width, (bottom-top+1)*height/rows] if horizontal
                           else [top*width/rows, 0, (bottom-top+1)*width/rows, height])
                    elements.append({"type": "line", "role": "answer_space", "bbox": None,
                        "bbox_px": box, "confidence": 0.55, "handwriting_status": "unknown"})
                start = None
    return elements
