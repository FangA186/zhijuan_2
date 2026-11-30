"""Inspect current public figure fit without rendering an exam or issuing model calls."""
import hashlib
import json
from pathlib import Path

from services.api.settings import settings
from services.api.repositories import PostgresJobRepository
from services.workbench.repository import WorkbenchRepository
from services.workbench.native_template_workflow import native_render_context
from services.workbench.native_display_frames import display_frame_map
from services.reference_layout.native_public import public_atoms
from services.reference_layout.native_components import remap_public_atoms
from services.reference_layout.native_graphic_renderer import native_scientific_png
from services import diagram_assets

OUT = Path(__file__).resolve().parent
repo = PostgresJobRepository()
job = repo.get_by_job_id('83f88d68-6d52-4852-a499-4bf6285f7bd7')
session = WorkbenchRepository(repo).get(job['workbench_session_id'])
rows = repo.results(job['job_id'])
layout, source = native_render_context(session, job, rows)
native = session['state']['native_template']
frames = display_frame_map(native, source)
atoms = public_atoms([row['candidate']['public'] for row in rows])
atoms, _ = remap_public_atoms(atoms, native['manifest'], layout['question_aliases'], layout['selector_aliases'])
from services.reference_layout.native_semantics_projection import projection
projected = projection(native)
items = []
for selector, (kind, block) in atoms.items():
    if kind != 'asset' or selector not in projected or projected[selector] not in frames:
        continue
    entry = {'selector': selector, 'frame_points': frames[projected[selector]]}
    try:
        raw = diagram_assets.load_native_diagram_png(block['asset_id'], block['alt'])
        spec = json.loads((diagram_assets.ASSET_DIR / (block['asset_id'] + '.json')).read_text())['spec']
        _, details = native_scientific_png(raw, spec, frames[projected[selector]])
        entry.update(status='PASS', **details)
    except (KeyError, OSError, TypeError, ValueError) as exc:
        entry.update(status='FAIL', error_type=type(exc).__name__, error_code=str(exc).split(':')[0][:160])
    items.append(entry)
report = {'job_id':job['job_id'], 'job_status':job['status'], 'job_version':job['version'],
          'session_version':session['version'], 'source_sha256':hashlib.sha256(source).hexdigest(),
          'figure_count':len(items), 'passed':sum(x['status']=='PASS' for x in items),
          'failed':sum(x['status']=='FAIL' for x in items), 'figures':items,
          'visual_acceptance':'NOT_RUN'}
(OUT / 'latest-public-figure-probe.json').write_text(json.dumps(report, ensure_ascii=False, indent=2))
print(json.dumps({k:v for k,v in report.items() if k != 'figures'}, ensure_ascii=False))
print(json.dumps([x for x in items if x['status']=='FAIL'],ensure_ascii=False))
