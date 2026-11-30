"""Independent native-binding outcome; failure never validates a rejected binding."""
from copy import deepcopy
import re
import jsonschema

from .structures import validate_structure
from .structure_capability import annotate_structure_capability
from .native_template_workflow import compile_proposal


def prepare_structure_stages(job, bundle, payload):
    value = deepcopy(payload)
    proposal = value.pop('native_binding_proposal', None)
    # All public structure constraints remain mandatory, including forbidden
    # content, identifiers, scores and group relations. Only the separate,
    # private native proposal is validated at the binding stage.
    value = validate_structure(value)
    value, capability = annotate_structure_capability(value, bundle)
    stage = {'status': 'PENDING', 'error_code': None}
    native = None
    if proposal is not None:
        try:
            if not isinstance(proposal, dict):
                raise ValueError('NATIVE_BINDING_INVALID')
            validate_structure({**value, 'native_binding_proposal': proposal})
            annotate_structure_capability({**value, 'native_binding_proposal': proposal}, bundle)
            native = compile_proposal(bundle, value, proposal,
                preserve_all_sections=bool(proposal.get('student_section_id') is None
                    and not job.get('repair_attempt')
                    and all(row.get('action') != 'exclude' for row in proposal.get('bindings', []))))
            stage['status'] = 'VALIDATED' if native is not None else 'PENDING'
        except (ValueError, jsonschema.ValidationError, KeyError, TypeError) as exc:
            if job.get('repair_attempt') or job.get('semantic_rebind'):
                raise
            stage = {'status': 'FAILED', 'error_code': str(exc) if
                re.fullmatch(r'NATIVE_[A-Z0-9_]{1,100}', str(exc)) else 'NATIVE_BINDING_INVALID'}
    if capability and stage['status'] == 'PENDING':
        stage['status'] = 'UNSUPPORTED'
    return value, native, capability, stage


def recover_structure_payload(result, observed, job):
    """Only a completed, fully decoded object may yield independently valid structure."""
    if (job.get('repair_attempt') or job.get('semantic_rebind')
            or result.status != 'FAILED' or not isinstance(result.payload, dict)
            or observed.get('hermes_native_status') != 'completed'
            or not (result.error_code or '').startswith('HERMES_OUTPUT_INVALID:')
            or result.payload.get('native_binding_proposal') is None):
        return None
    core = deepcopy(result.payload)
    core.pop('native_binding_proposal')
    try:
        validate_structure(core)
    except (ValueError, jsonschema.ValidationError, KeyError, TypeError):
        return None
    return result.payload
