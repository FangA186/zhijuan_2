"""Validate authored generation output before review and persistence."""


def check_generation(job, payload):
    from .validation import validate_paper, normalize_paper
    from .diagrams import prepare_drawings, assert_figure_references
    from .generation_normalization import normalize_authored_candidate
    raw, images = prepare_drawings(payload)
    confirmed_title = job['input']['spec'].get('title')
    if confirmed_title:
        raw['title'] = confirmed_title
    has_template = bool(
        (job.get('input') or {}).get('structure', {}).get('sections')
        or ((job.get('input') or {}).get('spec') or {}).get('layout_preferences', {}).get('source')
    )
    raw, stripped_top_notes = normalize_authored_candidate(raw, has_template=has_template)
    from .listening_script import listening_required, validate_listening
    listening = validate_listening(payload.get('listening'),
        required=listening_required(job['input'].get('structure')))
    paper = validate_paper({**normalize_paper(raw), 'revision': 1,
                            **({'listening': listening} if listening else {})})
    assert_figure_references(paper)
    from .reference_contract import validate_reference_contract
    validate_reference_contract(paper, job['input']['spec'].get('content_outline', {}).get('reference_contract'))
    from .question_styles import validate_question_styles
    validate_question_styles(paper, job['input']['spec'].get('question_styles'))
    intent = payload['scoring_intent']
    if not isinstance(intent.get('deferred_issues'), list):
        raise ValueError('评分待办结构无效')
    return {
        'paper': paper,
        'scoring_intent': intent,
        'generated_images': images,
        'stripped_top_notes': stripped_top_notes,
    }
