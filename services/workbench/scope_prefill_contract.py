"""Input identities and checks for an AI suggestion; never certify semantics."""
import json
from pathlib import Path
import jsonschema
from services.requirements.catalogue import digest
from services.requirements.input import session_epoch
from services.requirements.source_state import source_state


def epoch(session):
    root = Path(__file__).resolve().parents[2]
    return digest([session_epoch(session), source_state(session),
                   (root/'skills/scope-prefill/SKILL.md').read_text(),
                   (root/'contracts/scope-prefill-v1.schema.json').read_text()])


def collect(session):
    from services.requirements.sources import collect_sources
    from services.requirements.vision import manifest, payloads
    sources = [s for s in collect_sources(session, {'taught_scope': {'topics': ['待提取']}})
               if not s['id'].startswith('scope:')]
    if session['state'].get('curriculum_selection'):
        from services.requirements.selected_curriculum import selected_sources
        sources += selected_sources(session['state']['curriculum_selection'])
    images = manifest(session)
    image_sources = [{'source_id': 'image:'+row['asset_id'], 'asset_id': row['asset_id'],
                      'sha256': row['sha256']} for row in images]
    return {'sources': sources, 'images': image_sources,
            'reference_structure': session['state'].get('structure'),
            'previous_confirmation': session['state'].get('requirements_confirmation')}, payloads(images)


def validate(value, context):
    schema = json.loads((Path(__file__).resolve().parents[2]/'contracts/scope-prefill-v1.schema.json').read_text())
    jsonschema.validate(value, schema)
    texts = {s['id']: s['text'] for s in context['sources']}
    images = {s['source_id'] for s in context['images']}
    expected = set(texts) | images
    coverage = value['source_coverage']
    if not expected or len(coverage)!=len(expected) or {s['source_id'] for s in coverage}!=expected:
        raise ValueError('SCOPE_SOURCE_COVERAGE_INCOMPLETE')
    for evidence in value['evidence']:
        sid, quote = evidence['source_id'], evidence['quote']
        if sid not in expected or not quote.strip(): raise ValueError('SCOPE_EVIDENCE_INVALID')
        if sid in texts and quote not in texts[sid]: raise ValueError('SCOPE_TEXT_QUOTE_INVALID')
    if value['status']=='READY':
        if (not value['scope_text'].strip() or not value['evidence'] or value['questions']
                or any(s['status']!='read' for s in coverage)):
            raise ValueError('SCOPE_READY_WITH_UNRESOLVED_INPUT')
    elif not value['questions'] or (value['status']=='NO_SCOPE' and value['scope_text']):
        raise ValueError('SCOPE_UNRESOLVED_MUST_NOT_PREFILL')
    if value['scope_text'] and not value['evidence']:
        raise ValueError('SCOPE_EVIDENCE_REQUIRED')
    return value
