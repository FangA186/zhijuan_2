"""Role-specific final output contracts after native run termination is verified."""
import json
import re

from .text import safe_text, strip_json_fence
from .schema_validator import (validate_candidate, validate_template_parse_mapping,
    validate_template_structure, validate_workbench_command)


def decode_final_payload(request, state):
    if (request.role == 'template_search'
            and request.capability_grant_ref == 'isolated-local-template-search'
            and state.get('status') == 'completed' and state.get('completed') is True
            and not state.get('partial')):
        # Candidate identity and usability come only from trusted persisted tool records.
        # Never interpret the model's closing prose as candidates or proof of success.
        return {}, None
    payload = None
    try:
        payload = json.loads(strip_json_fence(state['output']))
        if not isinstance(payload, dict):
            raise ValueError('output is not a JSON object')
        if request.role in {'material_understanding', 'error_explainer'}:
            import jsonschema
            from .schema_validator import load_schema
            name = 'material-understanding-v1.schema.json' if request.role == 'material_understanding' else 'error-explanation-v1.schema.json'
            try: jsonschema.validate(payload, load_schema(name))
            except jsonschema.ValidationError as exc: raise ValueError("AGENT_RESULT_INVALID") from exc
        elif request.role == 'student_author':
            from .author_output import normalize_author_output
            payload = normalize_author_output(payload, getattr(request, 'input_payload', None))
            from .schema_validator import validate_student_candidate
            from tools.scoped_output_schema import schema_for_input, unwrap_input
            import jsonschema
            context = unwrap_input(getattr(request, 'input_payload', {}))
            if isinstance(context, dict) and context.get('native_student_contract') is True:
                try: jsonschema.validate(payload, schema_for_input('student_author', context))
                except jsonschema.ValidationError as exc:
                    detail = exc
                    while detail.context:
                        detail = jsonschema.exceptions.best_match(detail.context)
                    path = '/'.join(str(p) for p in detail.absolute_path)
                    path = path if re.fullmatch(r'[A-Za-z0-9_/.-]{1,180}', path) else 'root'
                    error = ValueError('STUDENT_WIRE_SCHEMA_INVALID')
                    bound = detail.validator_value if type(detail.validator_value) is int else None
                    error.diagnostic_code = f'student_wire:{detail.validator}:{path}' + (f':limit{bound}' if bound is not None else '')
                    raise error from exc
            validate_student_candidate(payload)
        elif request.role == 'template_semantic_rebind':
            import jsonschema
            from services.workbench.native_semantic_compiler import semantic_rebind_schema
            try: jsonschema.validate(payload, semantic_rebind_schema())
            except jsonschema.ValidationError as exc: raise ValueError('invalid semantic rebind proposal') from exc
        elif request.role == 'listening_material':
            import jsonschema
            from .schema_validator import load_schema
            try: jsonschema.validate(payload, load_schema('listening-material-v1.schema.json'))
            except jsonschema.ValidationError as exc: raise ValueError('LISTENING_MATERIAL_INVALID') from exc
        elif request.role == 'author':
            from .author_output import normalize_author_output
            payload = normalize_author_output(payload, getattr(request, 'input_payload', None))
            validate_candidate(payload)
        elif request.role == 'template_parser':
            validate_template_parse_mapping(payload)
        elif request.role in {'template_structure_parser', 'template_structure_repair'}:
            from services.workbench.structure_group_normalization import (complete_declared_membership,
                normalize_declared_groups)
            payload = normalize_declared_groups(payload)
            payload = complete_declared_membership(payload)
            if request.role == 'template_structure_parser':
                from services.workbench.structure_identifiers import (normalize_duplicate_section_ids,
                    normalize_section_question_collisions)
                from services.workbench.structure_score_normalization import normalize_score_closure
                payload = normalize_duplicate_section_ids(payload)
                payload = normalize_section_question_collisions(payload)
                payload = normalize_score_closure(payload)
            supplied = getattr(request, 'input_payload', {})
            from tools.scoped_output_schema import unwrap_input
            context = unwrap_input(supplied)
            if isinstance(context, dict) and 'source_page_contract' in context:
                # Exactly the provider envelope, followed by the unchanged
                # domain/source checks. Legacy persisted contracts stay readable.
                import jsonschema
                from tools.scoped_output_schema import schema_for_input
                capability = context.get('native_capability') or {}
                # In this route the server forbids a native binding. An omitted
                # field has the same meaning as null; all other fields stay strict.
                if (request.role == 'template_structure_parser' and capability.get('mode') == 'STRUCTURE_ONLY'
                        and capability.get('native_binding_supported') is False and context.get('native_structure_only')):
                    payload.setdefault('native_binding_proposal', None)
                try: jsonschema.validate(payload, schema_for_input(request.role, context))
                except jsonschema.ValidationError as exc:
                    path = '/'.join(str(p) if isinstance(p, int) or re.fullmatch(r'[A-Za-z_][A-Za-z0-9_-]{0,47}', str(p)) else '*'
                                    for p in exc.absolute_path)[:100] or 'root'
                    error = ValueError('STRUCTURE_WIRE_SCHEMA_INVALID')
                    error.diagnostic_code = f'wire:{exc.validator}:{path}'
                    raise error from exc
            from services.workbench.reference_page_vision import validate_readings
            payload = validate_readings(payload, context)
            validate_template_structure(payload)
            if request.role == 'template_structure_repair' and not isinstance(payload.get('native_binding_proposal'), dict):
                raise ValueError('repair requires an existing native binding proposal')
        elif request.role in {'scope_prefill', 'requirements_interpreter', 'requirements_reviewer', 'planner_repair'}:
            import jsonschema
            from .schema_validator import load_schema
            filename = {'scope_prefill': 'scope-prefill-v1.schema.json', 'requirements_interpreter': 'requirements-proposal-v1.schema.json', 'requirements_reviewer': 'requirements-review-v1.schema.json', 'planner_repair': 'planner-repair-v1.schema.json'}[request.role]
            try: jsonschema.validate(payload, load_schema(filename))
            except jsonschema.ValidationError as exc: raise ValueError('REQUIREMENTS_OUTPUT_INVALID') from exc
        elif request.role in {'layout_visual_reviewer', 'word_layout_editor', 'style_advisor', 'answer_layout_reader', 'material_image_reader', 'draft_author', 'paper_editor', 'scoring_planner', 'paper_reviewer', 'draft_layout_mapper', 'answer_author'}:
            import jsonschema
            from .schema_validator import load_schema
            filename = {'layout_visual_reviewer': 'layout-visual-review-v1.schema.json', 'word_layout_editor': 'word-layout-edit-v1.schema.json', 'style_advisor': 'style-advice-v1.schema.json', 'answer_layout_reader': 'answer-template-visual-v1.schema.json', 'material_image_reader': 'material-image-reading-v1.schema.json', 'draft_author': 'draft-generation-v1.schema.json',
                        'paper_editor': 'paper-operation-v1.schema.json',
                        'scoring_planner': 'scoring-plan-v1.schema.json',
                        'paper_reviewer': 'paper-review-v1.schema.json',
                        'draft_layout_mapper': 'draft-container-binding-v1.schema.json', 'answer_author': 'teacher-answers-v1.schema.json'}[request.role]
            if request.role == 'paper_reviewer' and request.schema_name == 'draft-difficulty-review-v1':
                filename = 'draft-difficulty-review-v1.schema.json'
            if request.role == 'draft_layout_mapper' and request.schema_name == 'preview-slot-mapping-v1':
                filename = 'preview-slot-mapping-v1.schema.json'
            schema = load_schema(filename)
            if filename == 'draft-difficulty-review-v1.schema.json':
                from tools.scoped_output_schema import difficulty_review_schema
                schema = difficulty_review_schema(schema, request.input_payload)
            if request.role == 'paper_reviewer':
                from tools.scoped_output_schema import paper_response_schema
                schema = paper_response_schema(schema, request.input_payload)
            try: jsonschema.validate(payload, schema)
            except jsonschema.ValidationError as exc: raise ValueError('DRAFT_FIRST_OUTPUT_INVALID') from exc
        elif request.role == 'planner':
            import jsonschema
            from tools.scoped_output_schema import schema_for_input
            context = getattr(request, 'input_payload', {})
            try: jsonschema.validate(payload, schema_for_input('planner', context.get('input', context)))
            except jsonschema.ValidationError as exc:
                raise ValueError('PLANNER_WIRE_SCHEMA_INVALID') from exc
        elif request.role == 'workbench_command':
            arguments = validate_workbench_command(payload)
            payload = {**payload, 'arguments_json': json.dumps(arguments, ensure_ascii=False)}
    except (ValueError, KeyError, TypeError) as exc:
        detail = getattr(exc, 'diagnostic_code', type(exc).__name__)
        if isinstance(exc, json.JSONDecodeError):
            detail += f':L{exc.lineno}:C{exc.colno}'
        rejected = payload if isinstance(payload, dict) else {'rejected_output': safe_text(state.get('output'))}
        return rejected, f'HERMES_OUTPUT_INVALID:{detail}'
    return payload, None
