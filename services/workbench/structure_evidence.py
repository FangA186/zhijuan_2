"""Version-bound workflow evidence; original registered files remain historical artifacts."""
import copy

STRUCTURE_EVIDENCE_KEYS = ('render_fit_report', 'requires_teacher_review', 'review_item_count',
    'file_job_id', 'failed_stage', 'failure_reason', 'confirmed_structure_version', 'authorized_spec_revision')


def invalidate_structure_evidence(workflow):
    result = copy.deepcopy(workflow or {})
    for key in STRUCTURE_EVIDENCE_KEYS:
        result.pop(key, None)
    return result


def native_report_binding(structure, native):
    manifest = (native or {}).get('manifest') or {}
    profile = (native or {}).get('semantic_profile') or {}
    return {'source_sha256': manifest.get('source_sha256'), 'manifest_digest': manifest.get('manifest_digest'),
            'structure_version': (structure or {}).get('version'),
            'semantic_profile_digest': profile.get('digest')}


def project_current_workflow_evidence(workflow, state):
    """Hide an unbound/stale report without persisting or relabeling historical evidence."""
    result = copy.deepcopy(workflow)
    native = state.get('native_template')
    report = result.get('render_fit_report')
    if not isinstance(native, dict) or not isinstance(report, dict):
        return result
    expected = native_report_binding(state.get('structure'), native)
    required = ('source_sha256', 'manifest_digest', 'structure_version')
    matches = all(expected.get(key) is not None and report.get(key) == expected[key] for key in required)
    if native.get('semantic_profile'):
        matches = matches and bool(expected['semantic_profile_digest']) \
            and report.get('semantic_profile_digest') == expected['semantic_profile_digest']
    if not matches:
        for key in ('render_fit_report', 'requires_teacher_review', 'review_item_count'):
            result.pop(key, None)
    return result
