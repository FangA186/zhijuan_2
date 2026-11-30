"""Development replay of the production renderer; no model calls or registration."""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[3]))
from services.api.settings import settings
from services.api.repositories import PostgresJobRepository
from services.workbench.repository import WorkbenchRepository
from services.workbench.native_template_workflow import native_render_context
from services.reference_layout.native_render import render_native_public
from services.reference_layout.native_context import native_public_context
from services.diagram_assets import load_native_diagram_png
from services.template_documents.source_conversion import docx_to_pdf
repo=PostgresJobRepository()
job=repo.get_by_job_id('052b2fa2-4030-4db8-9095-3f71a7313a81')
session=WorkbenchRepository(repo).get('90d500d0-2e7a-54d9-b98a-9e1150918887')
rows=repo.results(job['job_id'])
record,source=native_render_context(session,job,rows)
native=record['native_template']; semantic=native['semantic_profile']
structure=session['state']['structure']
docx=render_native_public(source,structure,native['manifest'],[r['candidate']['public'] for r in rows],
    public_context=native_public_context(job['spec_snapshot'],structure),
    numbering_roles=semantic['numbering_roles'],semantic_components=semantic['components'],
    question_aliases=record['question_aliases'],selector_aliases=record['selector_aliases'],
    asset_resolver=load_native_diagram_png)
out=Path(sys.argv[1]);out.mkdir(parents=True,exist_ok=True)
(out/'student.docx').write_bytes(docx)
(out/'student.pdf').write_bytes(docx_to_pdf(docx))
print('Saved actual production-renderer diagnostic artifacts only')
