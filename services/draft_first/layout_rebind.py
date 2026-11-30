"""Revalidate reusable container mappings on edits/restores; append a fresh binding."""
import json
from copy import deepcopy
from hashlib import sha256
from .layout_state import selected_layout
from .container_binding import compile_container_binding


def rebind_after_content(conn, sid, content):
    previous = selected_layout(conn, sid)
    if not previous:
        return
    if previous['preferences']['source'] in {'standard_draft_v1', 'reference_pdf_major_v1'}:
        return  # Standard layout has no content-to-template mapping to become stale.
    from .canonical_student_word import is_canonical
    if is_canonical(previous.get('compiled')):
        return  # The previous approved Word stays historical; edits require fresh candidate bytes.
    from services.template_search.storage import TemplateFileStore
    source = TemplateFileStore().read(previous['source']['storage_key'])
    if sha256(source).hexdigest() != previous['source']['sha256']:
        return  # Keep previous binding visibly stale; never adopt changed source bytes.
    try:
        compiled = compile_container_binding(source, content, previous['compiled']['proposal'])
    except ValueError:
        return  # New/reordered root sections need a new semantic proposal.
    mapping = {k: deepcopy(previous[k]) for k in ('source','preferences')}
    mapping['compiled'] = compiled
    revision = conn.execute('SELECT COALESCE(MAX(revision),0)+1 FROM draft_first_layout_bindings WHERE session_id=%s', (sid,)).fetchone()[0]
    hashes = {'source_sha256': previous['source']['sha256'],
              'layout_hash': previous['preferences']['layout_profile']['layout_hash']}
    conn.execute('INSERT INTO draft_first_layout_bindings(session_id,revision,layout_revision,content_revision,'
        'structure_version,template_hashes,strategy,mapping,check_result,render_assets,binding_hash) '
        'VALUES (%s,%s,%s,%s,1,%s::jsonb,%s,%s::jsonb,%s,%s::jsonb,%s)',
        (sid, revision, previous['layout_revision'], content['revision'], json.dumps(hashes),
         'reference_major_layout_v1', json.dumps(mapping,ensure_ascii=False), 'PASS', '[]', compiled['binding_hash']))
    conn.execute('UPDATE draft_first_sessions SET binding_revision=%s WHERE session_id=%s', (revision, sid))
