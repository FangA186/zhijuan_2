"""Retain explicit teacher form values across mode upgrades and refreshes."""
from copy import deepcopy

FIELDS = ('title', 'region', 'duration_minutes', 'purpose', 'difficulty_level', 'difficulty_distribution')


def remember_form(state, values):
    state['known_values'] = {**state.get('known_values', {}),
        **{key: deepcopy(values[key]) for key in FIELDS if values.get(key) is not None}}


def restore_legacy_form(conn, sid, state):
    job_id = (state.get('requirements_interpretation') or {}).get('job_id')
    if not job_id:
        return
    row = conn.execute("SELECT snapshot->'input'->'values' FROM generation_jobs "
        "WHERE snapshot->>'job_id'=%s AND snapshot->>'session_id'=%s", (job_id, sid)).fetchone()
    if row and isinstance(row[0], dict):
        remember_form(state, {**row[0], **state.get('known_values', {})})
