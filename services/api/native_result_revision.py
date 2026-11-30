"""Commit a new student result revision only after its old result was archived."""
import json
from services.exam.question_revisions import content_hash
from services.exam.generation_mode import validate_job_mode


def save_native_result_revision(conn, job, target, candidate, validation):
    revision = target.get('replacement_result_revision')
    sha = target.get('prior_result_hash')
    if validate_job_mode(job) != 'student_only' or type(revision) is not int or revision < 2:
        raise RuntimeError('Native result revision authorization missing')
    old = conn.execute('SELECT candidate,revision FROM generation_job_results WHERE job_id=%s AND slot_id=%s FOR UPDATE',
                       (job['job_id'], target['slot_id'])).fetchone()
    archive = conn.execute('SELECT content_hash FROM generation_job_result_revisions '
        'WHERE job_id=%s AND slot_id=%s AND revision=%s',
        (job['job_id'], target['slot_id'], revision-1)).fetchone()
    authorized = any(p.get('slot_id') == target['slot_id'] and p.get('prior_revision') == revision-1
        and p.get('prior_result_hash') == sha for audit in job.get('native_shape_repairs', [])
        for p in audit.get('prior_results', []))
    if (not authorized or not old or old[1] != revision-1 or content_hash(old[0]) != sha
            or not archive or archive[0] != sha):
        raise RuntimeError('Archived native result identity changed')
    cursor = conn.execute('UPDATE generation_job_results SET candidate=%s::jsonb,validation=%s::jsonb,revision=%s '
        'WHERE job_id=%s AND slot_id=%s AND revision=%s',
        (json.dumps(candidate), json.dumps(validation), revision, job['job_id'], target['slot_id'], revision-1))
    if cursor.rowcount != 1: raise RuntimeError('Native result revision CAS failed')
    for field in ('replacement_result_revision', 'prior_result_hash', 'native_revision_feedback'):
        target.pop(field, None)
