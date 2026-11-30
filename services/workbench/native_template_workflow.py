"""Private parser proposals compiled into source-bound system metadata.

System validation proves structural coverage, never teacher approval or fitness.
"""
import hashlib
import json
import re
from pathlib import Path

import jsonschema
from services.reference_layout.native_manifest import (compile_native_manifest, digest,
    native_source_inventory, source_tree, validate_manifest)
from services.reference_layout.native_model import parts
from services.reference_layout.native_selectors import flatten_selectors
from services.template_search.storage import TemplateFileStore


def native_source(bundle, file_store=None, normalization=None):
    from .native_source_access import read_native_source
    return read_native_source(bundle, file_store or TemplateFileStore(), normalization)


def parser_native_input(bundle, normalization=None):
    from .native_source_input import parser_native_input as read_input
    return read_input(bundle, normalization)


def question_slots(structure):
    from .template_binding import project_structure, _leaves
    projected, _ = project_structure(structure)
    result = {}
    for source_section, section in zip(structure['sections'], projected['sections'], strict=True):
        leaves = [leaf for question in source_section['questions'] for leaf in _leaves(question)]
        if len(leaves) != len(section['slots']): raise ValueError('NATIVE_SLOT_MAPPING_INCOMPLETE')
        for (question, _), slot in zip(leaves, section['slots'], strict=True):
            result[question['id']] = slot['slot_id']
        group_targets = {}
        for (_, source_group), slot in zip(leaves, section['slots'], strict=True):
            if source_group:
                target = slot.get('material_group_id')
                if not target or source_group in group_targets and group_targets[source_group] != target:
                    raise ValueError('NATIVE_MATERIAL_GROUP_MAPPING_AMBIGUOUS')
                group_targets[source_group] = target
        for question in source_section['questions']:
            if question.get('children'):
                group = question.get('material_group_id')
                if group in group_targets: result[question['id']] = group_targets[group]
    return result


def compile_proposal(bundle, structure, proposal, *, semantic_profile=None, normalization=None, preserve_all_sections=False):
    source = native_source(bundle, normalization=normalization)
    if source is None:
        if proposal: raise ValueError('NATIVE_PROPOSAL_WITHOUT_WORD_SOURCE')
        return None
    if not proposal: return None  # Historical structures remain on their old locked path.
    from .native_proposal import strict_proposal, internal_proposal
    schema = json.loads((Path(__file__).resolve().parents[2] /
        'contracts/template-structure-v1.schema.json').read_text())['properties']['native_binding_proposal']
    proposal = strict_proposal(proposal)
    jsonschema.validate(proposal, schema)
    proposal = internal_proposal(proposal)
    if proposal['source_sha256'] != hashlib.sha256(source).hexdigest():
        raise ValueError('NATIVE_PROPOSAL_SOURCE_CHANGED')
    from services.reference_layout.native_semantics import question_slots_v2
    slots = question_slots_v2(structure) if semantic_profile else question_slots(structure)
    context = {'context/title', 'context/grade_label', 'context/subject_label',
        'context/grade_subject_label', 'context/total_score', 'context/duration_minutes'}
    context.update(f"context/section/{section['id']}/title" for section in structure['sections'])
    from .native_system_assets import compile_system_assets
    system_assets = compile_system_assets(source, bundle, proposal['bindings'])
    context.update(proof['selector'] for proof in system_assets)
    from .native_prelude_context import compile_prelude_context
    prelude = compile_prelude_context(source, structure, proposal['bindings'],
        (semantic_profile or {}).get('component_roles'), required=normalization is not None)
    if prelude: context.update(part['selector'] for part in prelude['parts'])
    used, owners = set(), set()
    for entry in proposal['bindings']:
        selectors = flatten_selectors(entry['selectors']) + flatten_selectors(list(entry['images'].values()))
        for selector in selectors:
            if selector in used: raise ValueError('NATIVE_SELECTOR_DUPLICATE')
            used.add(selector)
            if selector in context: continue
            owner, _, suffix = selector.partition('/')
            if owner not in slots or not re.fullmatch(r'(prompt/\d+|option/[A-Za-z0-9_-]+/\d+)(/(header/\d+|cell/\d+/\d+))?', suffix):
                raise ValueError('NATIVE_SELECTOR_INVALID')
            owners.add(owner)
        if entry.get('answer_space_for') and entry['answer_space_for'] not in slots:
            raise ValueError('NATIVE_ANSWER_SPACE_OWNER_INVALID')
    required = {owner for owner, slot in slots.items() if ':slot:' in slot}
    from .native_virtual_groups import covered_range_parents
    owners |= covered_range_parents(source, structure, proposal['bindings'],
        (semantic_profile or {}).get('component_roles'))
    if not required <= owners: raise ValueError('NATIVE_QUESTION_COVERAGE_INCOMPLETE')
    from .native_asset_semantics import validate_asset_semantics
    semantics = validate_asset_semantics(proposal.get('asset_semantics', {}), proposal['bindings'], slots)
    if normalization is not None:
        from .native_private_image_geometry import validate_display_shapes
        validate_display_shapes(source, proposal['bindings'], semantics)
    manifest = compile_native_manifest(source, structure, proposal['bindings'],
        student_section_id=proposal.get('student_section_id'), preserve_all_sections=preserve_all_sections)
    validate_manifest(source, structure, manifest)
    if semantic_profile:
        from services.reference_layout.native_semantics import compile_profile
        semantic_profile = compile_profile(source, structure, manifest, semantic_profile['component_roles'])
    from .native_source_access import normalization_record
    return {**({'prelude_context': prelude} if prelude is not None else {}), **({'system_assets': system_assets} if system_assets else {}), **normalization_record(normalization), **({'semantic_profile': semantic_profile} if semantic_profile else {}),
        'schema_version': 1, 'manifest': manifest, 'question_slots': slots,
        'asset_semantics': semantics, 'semantic_digest': digest(semantics),
        'system_validation': {'status': 'DRAFT_ONLY_READY', 'validator': 'native-binding-admission.v1',
            'renderer_version': manifest['source_validation']['renderer_version'],
            'source_validation_digest': digest(manifest['source_validation']), 'publication_approved': False,
            'source_sha256': manifest['source_sha256'], 'structure_digest': digest(structure),
            'manifest_digest': manifest['manifest_digest'],
            'scope': 'source-anchor-and-selector-coverage', 'semantic_review': 'REVIEW', 'render_fit': 'NOT_RUN'}}


def freeze_native(record, structure, bundle):
    if not record or record.get('system_validation', {}).get('status') != 'DRAFT_ONLY_READY':
        raise ValueError('NATIVE_SYSTEM_VALIDATION_REQUIRED')
    normalization = record.get('source_normalization')
    source = native_source(bundle, normalization=normalization)
    from .native_source_access import normalization_identity
    identity = normalization_identity(normalization) if normalization is not None else {}
    if any(record.get(k) != v for k, v in identity.items()):
        raise ValueError('NATIVE_NORMALIZATION_RECORD_CHANGED')
    from .native_system_assets import system_assets_identity
    identity.update(system_assets_identity(source, bundle, record))
    from .native_prelude_context import prelude_identity
    identity.update(prelude_identity(source, structure, record))
    manifest = record['manifest']
    validate_manifest(source, structure, manifest)
    from .native_asset_semantics import validate_asset_semantics
    semantics = validate_asset_semantics(record.get('asset_semantics', {}), manifest['entries'], record['question_slots'])
    if normalization is not None:
        from .native_private_image_geometry import validate_display_shapes
        validate_display_shapes(source, manifest['entries'], semantics)
    if record.get('semantic_digest') != digest(semantics): raise ValueError('NATIVE_ASSET_SEMANTICS_CHANGED')
    from services.workbench.native_semantic_freeze import validate_profile
    profile_digest = validate_profile(source, structure, record)
    validation = record['system_validation']
    if (validation.get('source_validation_digest') != digest(manifest['source_validation'])
            or validation.get('renderer_version') != manifest['source_validation']['renderer_version']
            or validation.get('source_sha256') != manifest['source_sha256']
            or validation.get('publication_approved') is not False
            or validation.get('manifest_digest') != manifest['manifest_digest']
            or validation.get('structure_digest') != digest(structure)
            or (not profile_digest and record['question_slots'] != question_slots(structure))):
        raise ValueError('NATIVE_SYSTEM_VALIDATION_STALE')
    return {**identity, **({'semantic_profile_digest': profile_digest} if profile_digest else {}),
        'mode': 'native', 'template_id': structure['template_id'],
        'source_sha256': manifest['source_sha256'], 'manifest_digest': manifest['manifest_digest'],
        'structure_digest': digest(structure), 'structure_version': structure['version'], 'semantic_digest': digest(semantics)}


def native_render_context(session, job, rows):
    from services.template_documents.repository import TemplateDocumentRepository
    state = session['state']
    record, structure = state.get('native_template'), state['structure']
    bundle = TemplateDocumentRepository().get_source_bundle(structure['template_id']) or {}
    frozen = freeze_native(record, structure, bundle)
    snapshot = dict(job.get('reference_layout_snapshot') or {})
    from services.reference_layout.fidelity_policy import resolve
    resolve(snapshot.pop('fidelity_policy', None))
    if snapshot != frozen or job.get('workbench_session_id') != session['session_id']:
        raise ValueError('NATIVE_JOB_SNAPSHOT_STALE')
    actual = {}
    def visit(question):
        slot = question.get('template_slot_id')
        if slot:
            if slot in actual: raise ValueError('NATIVE_TEMPLATE_SLOT_DUPLICATE')
            actual[slot] = question['local_id']
        for child in question.get('children', []): visit(child)
    for row in rows: visit(row['candidate']['public'])
    aliases = {owner: actual.get(slot) for owner, slot in record['question_slots'].items()}
    if any(not value for value in aliases.values()):
        raise ValueError('NATIVE_GENERATED_ALIAS_MISSING')
    from services.reference_layout.native_semantics_projection import projection
    projected = projection(record)
    selector_aliases = {source: f'{actual[target]}/{path}' for source, (target, path) in projected.items()}
    return {'backend': 'native_public_v1', 'native_template': record,
        'question_aliases': aliases, 'selector_aliases': selector_aliases}, native_source(bundle, normalization=record.get('source_normalization'))


def native_admission(session):
    from services.template_documents.repository import TemplateDocumentRepository
    structure = session['state'].get('structure') or {}
    bundle = TemplateDocumentRepository().get_source_bundle(structure['template_id']) or {}
    return freeze_native(session['state']['native_template'], structure, bundle)


from .native_structure_recompile import recompile_structure
