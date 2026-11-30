"""Choose and map a readable right-angle photo orientation."""


def score(orientation):
    rows = orientation["text"]
    return sum(row["confidence"] for row in rows) + min(len(rows), 40) * 0.02


def horizontal_spread(orientation):
    points = sorted(row["bbox"][0] + row["bbox"][2]/2 for row in orientation["text"])
    gaps = [(right-left, index) for index, (left, right) in enumerate(zip(points, points[1:]), 1)]
    if not gaps:
        return 0
    gap, count = max(gaps)
    return gap if 0.2*len(points) <= count <= 0.8*len(points) else 0


def choose(orientations, raw_size):
    by_angle = {int(row["rotation"]): row for row in orientations}
    best = max(orientations, key=score)
    spread = [row for angle, row in by_angle.items() if angle in (90, 270)
              and horizontal_spread(row) >= 0.075]
    if raw_size[1] > raw_size[0] and spread:
        return max(spread, key=score), "spread"
    upright = by_angle.get(0)
    if upright and score(best)-score(upright) < 2.0:
        return upright, "ambiguous_preserve_source"
    return best, "ocr_score"


def rotation_matrix(degrees, width, height):
    matrices = {0: [[1, 0, 0], [0, 1, 0], [0, 0, 1]],
        90: [[0, -1, height], [1, 0, 0], [0, 0, 1]],
        180: [[-1, 0, width], [0, -1, height], [0, 0, 1]],
        270: [[0, 1, 0], [-1, 0, width], [0, 0, 1]]}
    return matrices[degrees % 360]


def matrix_product(left, right):
    return [[sum(left[row][k]*right[k][col] for k in range(3)) for col in range(3)]
            for row in range(3)]


def exif_matrix(orientation, width, height):
    return {
        1: ([[1, 0, 0], [0, 1, 0], [0, 0, 1]], width, height),
        2: ([[-1, 0, width], [0, 1, 0], [0, 0, 1]], width, height),
        3: ([[-1, 0, width], [0, -1, height], [0, 0, 1]], width, height),
        4: ([[1, 0, 0], [0, -1, height], [0, 0, 1]], width, height),
        5: ([[0, 1, 0], [1, 0, 0], [0, 0, 1]], height, width),
        6: ([[0, -1, height], [1, 0, 0], [0, 0, 1]], height, width),
        7: ([[0, -1, height], [-1, 0, width], [0, 0, 1]], height, width),
        8: ([[0, 1, 0], [-1, 0, width], [0, 0, 1]], height, width),
    }.get(orientation, ([[1, 0, 0], [0, 1, 0], [0, 0, 1]], width, height))
