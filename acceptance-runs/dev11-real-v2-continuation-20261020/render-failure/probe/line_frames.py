"""Group proven paragraph URI rectangles by physical page, column and line."""
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
raw = json.loads((HERE / 'urn-body-runs-frames.json').read_text())
result = {}
for label, paragraphs in raw.items():
    result[label] = {}
    for pid, entries in paragraphs.items():
        groups = {}
        for entry in entries:
            rect = entry['rect']
            column = 1 if (rect[0] + rect[2]) / 2 < 632.825 else 2
            groups.setdefault((entry['page'], column), []).append(rect)
        segments = []
        for (page, column), rectangles in sorted(groups.items()):
            lines = []
            for rect in sorted(rectangles, key=lambda value: (-value[3], value[0])):
                matches = [line for line in lines if min(line[3], rect[3]) - max(line[1], rect[1]) > 0.5]
                if matches:
                    line = matches[0]
                    line[:] = [min(line[0], rect[0]), min(line[1], rect[1]),
                               max(line[2], rect[2]), max(line[3], rect[3])]
                else:
                    lines.append(list(rect))
            segments.append({'page': page, 'column': column, 'line_count': len(lines),
                'line_rectangles': lines, 'frame_height_pt': max(r[3] for r in lines) - min(r[1] for r in lines)})
        result[label][pid] = {'segments': segments,
                             'total_line_count': sum(segment['line_count'] for segment in segments),
                             'total_segment_frame_height_pt': sum(segment['frame_height_pt'] for segment in segments)}
common = sorted(set(result['source']) & set(result['actual']), key=lambda pid: int(pid[5:]))
comparisons = [{'paragraph_id': pid, 'source_lines': result['source'][pid]['total_line_count'],
                'actual_lines': result['actual'][pid]['total_line_count'],
                'source_frame_height_pt': result['source'][pid]['total_segment_frame_height_pt'],
                'actual_frame_height_pt': result['actual'][pid]['total_segment_frame_height_pt']}
               for pid in common]
(HERE / 'body-line-frames.json').write_text(json.dumps(result, indent=2))
(HERE / 'body-frame-comparison.json').write_text(json.dumps(comparisons, indent=2))
print(json.dumps({'paired_paragraphs': len(common),
                  'paragraphs_with_fewer_actual_lines': [x for x in comparisons if x['actual_lines'] < x['source_lines']]}))
