"""Read-only: measure per-component ink overflow of the current Yunnan render."""
import json
from pathlib import Path
import pypdfium2 as pdfium
from tools.local_runtime_config import load_dotenv

load_dotenv()
from services.workbench.repository import WorkbenchRepository
from services.workbench.pdf_component_content import component_values
from services.api.repositories import PostgresJobRepository

r = Path(__file__).parent
sid = '4b2e0aa7-7229-5295-8274-9a63b08f084a'
repo = PostgresJobRepository()
session = WorkbenchRepository(repo).get(sid)
state = session['state']
job = repo.get_by_job_id(state['workflow']['generation_job_id'])
rows = repo.results(job['job_id'])
by_id = {row['slot_id']: row['candidate']['public'] for row in rows}
questions = [by_id[slot['slot_id']] for slot in job['plan_snapshot']['slots']]
structure = state['structure']
binding = state['pdf_component_template']['binding']
values = component_values(binding, questions, structure)
failures = json.loads((r / 'yunnan-current-render-failure.json').read_text())
ids = [i['component'] for i in failures['issues'] if i.get('component')]
rows_by_id = {row['id']: row for row in binding['furniture'] + binding['components']}

document = pdfium.PdfDocument(str(r / 'yunnan-current-failed.pdf'))
report = []
for cid in ids:
    row = rows_by_id[cid]
    b = row['bbox']
    page = document[row['page'] - 1]
    h = page.get_size()[1]
    text = page.get_textpage()
    boxes = []
    for i in range(text.count_chars()):
        if not text.get_text_range(i, 1).strip():
            continue
        x0, y0, x1, y1 = text.get_charbox(i)
        rect = (x0, h - y1, x1, h - y0)
        cx = (rect[0] + rect[2]) / 2
        cy = (rect[1] + rect[3]) / 2
        if b['x'] - .5 <= cx <= b['x'] + b['width'] + .5 and b['y'] - .5 <= cy <= b['y'] + b['height'] + .5:
            boxes.append(rect)
    text.close()
    if boxes:
        ink = [min(x[0] for x in boxes), min(x[1] for x in boxes),
               max(x[2] for x in boxes), max(x[3] for x in boxes)]
        delta = {'left': round(b['x'] - ink[0], 2), 'top': round(b['y'] - ink[1], 2),
                 'right': round(ink[2] - (b['x'] + b['width']), 2),
                 'bottom': round(ink[3] - (b['y'] + b['height']), 2)}
    else:
        ink, delta = None, None
    value = values.get(cid)
    report.append({'id': cid, 'page': row['page'], 'bbox': b, 'style': row.get('style'),
                   'text': value if isinstance(value, str) else f'[ASSET {value}]',
                   'ink': [round(x, 2) for x in ink] if ink else None, 'delta': delta})
print(json.dumps(report, ensure_ascii=False, indent=1))
(r / 'yunnan-overflow-diagnostic.json').write_text(json.dumps(report, ensure_ascii=False, indent=1))
