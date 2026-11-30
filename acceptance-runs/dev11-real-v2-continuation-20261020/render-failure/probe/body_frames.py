"""Compare raster ink and recover paragraph-labelled URI link rectangles only."""
from collections import defaultdict
from pathlib import Path
import json
import re
from PIL import ImageChops
import pypdfium2 as pdfium

HERE = Path(__file__).resolve().parent
PREFIX = 'urn:zhijuan-probe:'
summary = {'scope': 'offline private geometry proof, no source prose or production change'}
frames = {}
for label, baseline in [('source', HERE.parent / 'source-student.pdf'), ('actual', HERE.parent / 'student.pdf')]:
    original = pdfium.PdfDocument(baseline)
    probe = pdfium.PdfDocument(HERE / (label + '-urn-body-runs-probe.pdf'))
    diffs = []
    for index in range(len(original)):
        left = original[index].render(scale=1).to_pil().convert('RGB')
        right = probe[index].render(scale=1).to_pil().convert('RGB')
        diff = ImageChops.difference(left, right)
        changed = sum(pixel != (0, 0, 0) for pixel in diff.getdata())
        diffs.append({'page': index + 1, 'size': list(left.size), 'changed_rgb_pixels': changed,
                      'diff_bbox': diff.getbbox()})
        diff.save(HERE / (label + '-urn-body-runs-page-' + str(index + 1) + '-diff.png'))
    original.close(); probe.close()
    metadata = json.loads((HERE / (label + '-urn-body-runs-anchors.json')).read_text())
    grouped = defaultdict(list)
    for item in metadata['annotations']:
        if not item['dest'].startswith(PREFIX): raise ValueError('Unexpected URI')
        pid = item['dest'][len(PREFIX):]
        if not re.fullmatch(r'xml-p[1-9][0-9]*', pid): raise ValueError('Invalid paragraph anchor')
        rect = item['rect']
        if len(rect) != 4 or rect[2] <= rect[0] or rect[3] <= rect[1]: raise ValueError('Invalid rectangle')
        grouped[pid].append({'page': item['page'], 'rect': rect})
    frames[label] = dict(grouped)
    summary[label] = {'raster_diffs': diffs, 'unique_paragraph_ids': len(grouped),
                      'link_rectangles': len(metadata['annotations'])}
summary['shared_paragraph_ids'] = len(set(frames['source']) & set(frames['actual']))
summary['source_only_paragraph_ids'] = sorted(set(frames['source']) - set(frames['actual']))
summary['actual_only_paragraph_ids'] = sorted(set(frames['actual']) - set(frames['source']))
(HERE / 'urn-body-runs-frames.json').write_text(json.dumps(frames, indent=2))
(HERE / 'urn-body-runs-raster-and-frame-summary.json').write_text(json.dumps(summary, indent=2))
print(json.dumps(summary))
