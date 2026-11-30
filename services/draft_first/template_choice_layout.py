"""Use repeated tab-separated source option rows as column evidence only."""
import re
from collections import Counter
from copy import deepcopy
from docx.oxml.ns import qn
from docx.text.paragraph import Paragraph


def configure_reference_options(document, blocks, proposal, typography):
    counts = []
    number_suffixes = []
    question_spacing = []
    for entry in proposal['source_blocks']:
        if entry['role'] != 'replaced_content':
            continue
        for element in blocks[entry['block_id']].iter(qn('w:p')):
            text = Paragraph(element, document).text.strip()
            parts = text.split('\t')
            number = re.match(r'^\d{1,3}([.．、])(?!\d)\s*\S', text)
            if number:
                number_suffixes.append(number.group(1))
            spacing = element.find('./' + qn('w:pPr') + '/' + qn('w:spacing'))
            if spacing is not None and re.match(r'^\d{1,3}[.．、](?!\d)\s*\S', text):
                question_spacing.append(spacing)
            # Math/drawing-only choices still have visible A-D labels in w:t.
            labels = [re.match(r'^([A-H])[.．、)]', part.strip()) for part in parts]
            has_payload = any(re.sub(r'^[A-H][.．、)]', '', part.strip()).strip() for part in parts) or bool(
                element.xpath('.//m:oMath|.//w:drawing|.//w:pict|.//w:object'))
            if len(parts) in (2, 4) and all(labels) and len({m.group(1) for m in labels}) == len(parts) and has_payload:
                counts.append(len(parts))
    if number_suffixes:
        suffix, count = Counter(number_suffixes).most_common(1)[0]
        if count >= 3 and count * 2 > len(number_suffixes):
            document._reference_number_suffix = suffix
    # Conflicting or isolated rows cannot establish a template-wide pattern.
    if len(counts) >= 2 and len(set(counts)) == 1:
        document._reference_option_columns = counts[0]
        document._reference_option_style = typography['body']
    elif len(counts) >= 3:
        document._reference_adaptive_options = True
        document._reference_option_widths = tuple(sorted(set(counts)))
        document._reference_option_style = typography['body']
    # An instruction line can have larger spacing than the actual questions.
    # Use repeated source question spacing, never invented compression values.
    signatures = Counter(tuple(sorted(s.attrib.items())) for s in question_spacing)
    if signatures:
        signature, count = signatures.most_common(1)[0]
        if count >= 3 and count * 2 > len(question_spacing):
            document._reference_question_spacing = deepcopy(next(
                s for s in question_spacing if tuple(sorted(s.attrib.items())) == signature))
