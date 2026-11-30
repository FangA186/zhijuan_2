"""Distinguish supported frozen role/shape repair from unrelated fresh rebinding."""
from services.reference_layout.native_selectors import flatten_selectors


def rejected_feedback_candidate(previous, job, bundle):
    if (not previous or previous.get('status') != 'FAILED' or previous.get('semantic_rebind') is not True
            or any(previous.get(key) != job.get(key) for key in
                   ('template_id', 'workbench_session_id', 'source_revision', 'semantic_frozen',
                    'semantic_original_structure', 'semantic_original_native'))):
        return False
    proposal = previous.get('semantic_proposal')
    if not isinstance(proposal, dict): return False
    from .native_semantic_compiler import compile_semantic_rebind, semantic_rebind_schema
    import jsonschema
    try:
        jsonschema.validate(proposal, semantic_rebind_schema())
        for entry in proposal['bindings']:
            selectors = flatten_selectors(entry['selectors']) + [image['selector'] for image in entry['images']]
            for selector in selectors:
                if selector.startswith('context/'): continue
                # Bound numeric indices before any skeleton or sparse-table expansion.
                if len(selector) > 200 or any(len(part) > 2 for part in selector.split('/')[2:] if part.isdigit()):
                    return False
        compile_semantic_rebind(bundle, job['semantic_original_structure'], proposal, job['semantic_original_native'])
    except ValueError as error:
        return str(error) in {'NATIVE_SEMANTIC_MATERIAL_OWNER_INVALID', 'NATIVE_REPAIR_PUBLIC_SHAPE_NOT_CLOSED'}
    except (jsonschema.ValidationError, KeyError, TypeError, IndexError):
        return False
    return False
