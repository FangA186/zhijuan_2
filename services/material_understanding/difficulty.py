"""Recover explicit three-band ratios from completed pre-distribution records."""
import re
import unicodedata

from services.draft_first.difficulty import TIERS


RATIO = r'(\d{1,3})\s*:\s*(\d{1,3})\s*:\s*(\d{1,3})'
TEACHER_RATIO = re.compile(r'(?:试卷)?难度(?:比例|配比)?\s*(?:为|是|按)?\s*:?\s*' + RATIO)


def explicit_legacy_distribution(messages, summary):
    """Require a standalone teacher instruction corroborated by the saved interpretation."""
    if not isinstance(summary, str):
        return None
    requested = set()
    for message in messages:
        if message.get('role') != 'user':
            continue
        text = unicodedata.normalize('NFKC', message.get('text') or '')
        for clause in re.split(r'[,;。！？!?\n]', text):
            if '难度' not in clause:
                continue
            match = TEACHER_RATIO.fullmatch(clause.strip())
            if not match:
                return None
            requested.add(tuple(map(int, match.groups())))
    reported = {tuple(map(int, parts)) for parts in re.findall(RATIO, unicodedata.normalize('NFKC', summary))}
    if len(requested) != 1 or requested != reported:
        return None
    parts = requested.pop()
    total = sum(parts)
    if not total or any(100 * part % total for part in parts):
        return None
    return dict(zip(TIERS, (100 * part // total for part in parts), strict=True))
