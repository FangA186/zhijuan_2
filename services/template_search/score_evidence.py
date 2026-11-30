"""Only assign scores supported by each item or an unscoped uniform header."""
import re

EACH = re.compile(r'每(?:小题|题)\s*(\d+(?:\.\d+)?)\s*分')
ITEM = re.compile(r'(?:满分|分值)[:：\s]*(\d+(?:\.\d+)?)\s*分')
SCOPED = re.compile(r'第\s*\d+(?:\s*[-—–~～至到]\s*第?\s*\d+)?\s*题|(?:前|后)\s*[\d一二三四五六七八九十]+\s*题')


def document_scores(raw, count):
    scores = [int(round(float(match.group(1)) * 100)) for item in raw['questions']
              if (match := ITEM.search(item.get('line', '')))]
    matches = list(EACH.finditer(raw['header_line']))
    # ponytail: ranged scores remain unknown for teacher correction; add range parsing only when needed.
    each = matches[0] if len(matches) == 1 and not SCOPED.search(raw['header_line']) else None
    if count is not None and not scores and each:
        scores = [int(round(float(each.group(1)) * 100))] * count
    consistent = not scores or len(scores) == count
    if scores and each:
        expected = int(round(float(each.group(1)) * 100))
        consistent = consistent and all(score == expected for score in scores)
    return scores, consistent
