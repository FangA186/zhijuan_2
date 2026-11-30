"""First binding proposal admission, without a fabricated previous manifest."""
import jsonschema
from .native_semantic_compiler import semantic_rebind_schema


def compile_initial_binding(bundle, frozen_structure, payload, *, normalization, feedback=None):
    jsonschema.validate(payload, semantic_rebind_schema())
    if feedback and feedback.get('kind') == 'trusted_rejected_candidate':
        from .native_template_workflow import native_source
        from .native_binding_bounded_repair import derive_empty_part_scope, validate_scoped_repair
        previous = feedback['candidate']
        scope = derive_empty_part_scope(native_source(bundle, normalization=normalization), frozen_structure, previous)
        if scope is not None: validate_scoped_repair(payload, previous, scope)
    from .native_source_scaffolding import normalize_scaffolding
    from .native_template_workflow import native_source
    from .native_margin_binding import normalize_public_margins
    payload = normalize_public_margins(native_source(bundle, normalization=normalization), payload)
    payload = normalize_scaffolding(native_source(bundle, normalization=normalization), frozen_structure, payload)
    from .native_parent_material import normalize_parent_material
    payload = normalize_parent_material(native_source(bundle, normalization=normalization), frozen_structure, payload)
    from .native_inline_choice_binding import normalize_inline_choices
    payload = normalize_inline_choices(native_source(bundle, normalization=normalization), frozen_structure, payload)
    from .native_gap_binding import normalize_embedded_gaps
    payload = normalize_embedded_gaps(native_source(bundle, normalization=normalization), frozen_structure, payload)
    jsonschema.validate(payload, semantic_rebind_schema())
    from .native_initial_choices import validate_initial_choices
    from .native_proposal import internal_proposal
    from .native_template_workflow import compile_proposal
    from .structure_repair_shape import validate_shape_closure
    from services.reference_layout.native_semantics_projection import projection
    proposal = {key: value for key, value in payload.items() if key != 'component_roles'}
    record = compile_proposal(bundle, frozen_structure, proposal,
        semantic_profile={'component_roles': payload['component_roles']}, normalization=normalization, preserve_all_sections=True)
    from .native_shared_choices import shared_choice_banks
    banks = shared_choice_banks(record,native_source(bundle,normalization=normalization),frozen_structure)
    shared_owners = {owner for bank in banks.values() for owner in bank['source_owners']}
    validate_initial_choices(frozen_structure,internal_proposal(payload)['bindings'],shared_choice_owners=shared_owners)
    validate_shape_closure(record)
    projection(record)
    return record
