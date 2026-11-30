"""Bind PDF geometry and the source digest in the same transaction as the preview job."""
import json
from .pdf_major_layout import STRATEGY, reference_preferences
from .layout_state import selected_layout


def bind_pdf_layout(repo, conn, sid, state, content_revision):
    structure = state.get('structure') or state.get('mineru_outline') or {}
    preferences = reference_preferences(structure)
    selected = selected_layout(conn, sid)
    if selected and selected['preferences'] == preferences:
        return False
    mapping = {'preferences': preferences, 'compiled': None, 'source': preferences['layout_profile']['source']}
    layout_rev,binding_rev = conn.execute(
        'SELECT COALESCE(MAX(layout_revision),0)+1,COALESCE(MAX(revision),0)+1 '
        'FROM draft_first_layout_bindings WHERE session_id=%s',(sid,)).fetchone()
    fingerprint = repo.hash([mapping, content_revision, layout_rev])
    conn.execute('INSERT INTO draft_first_layout_bindings(session_id,revision,layout_revision,content_revision,'
                 'structure_version,template_hashes,strategy,mapping,check_result,render_assets,binding_hash) '
                 'VALUES (%s,%s,%s,%s,%s,%s::jsonb,%s,%s::jsonb,%s,%s::jsonb,%s)',
                 (sid,binding_rev,layout_rev,content_revision,structure.get('version', 1),
                  json.dumps(mapping['source']),STRATEGY,json.dumps(mapping),'PASS','[]',fingerprint))
    conn.execute('UPDATE draft_first_sessions SET layout_revision=%s,binding_revision=%s WHERE session_id=%s',
                 (layout_rev,binding_rev,sid))
    repo._invalidate(conn,sid)
    return True


def require_pdf_previews(conn, sid, layout, content_rev, scoring_rev, structure):
    if not layout or layout['preferences']['source'] != STRATEGY:
        return
    if layout['source']['template_id'] != (structure or {}).get('template_id'):
        raise ValueError('PDF 来源已变化，请重新生成版式预览')
    kinds = conn.execute("SELECT DISTINCT kind FROM draft_first_artifacts WHERE session_id=%s "
                         "AND confirmation_id IS NULL AND binding_revision=%s AND content_revision=%s "
                         "AND COALESCE(scoring_revision,0)=%s AND status='READY'",
                         (sid,layout['binding_revision'],content_rev,scoring_rev or 0)).fetchall()
    if not {'student_docx','student_pdf'} <= {row[0] for row in kinds}:
        raise ValueError('请先生成并核对当前版本的 PDF 参考版式预览')
