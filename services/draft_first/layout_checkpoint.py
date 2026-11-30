"""Durable render checkpoints retain applied edits and both preview references."""
from copy import deepcopy

MAX_RENDER_CHECKPOINTS = 200


def render_checkpoint(job, output, compiled, rounds):
    current = {key: deepcopy(output[key]) for key in
               ('previews', 'quality', 'candidate_sha256', 'review_geometry') if key in output}
    current['compiled'] = deepcopy(compiled)
    history = deepcopy(job.get('render_history') or [])
    candidate = current.get('candidate_sha256')
    if not history or history[-1]['candidate_sha256'] != candidate:
        if len(history) >= MAX_RENDER_CHECKPOINTS:
            raise ValueError('版式渲染记录已达上限，保留历史并停止')
        history.append({'candidate_sha256': candidate, 'applied_repair_rounds': rounds,
                        'content_revision': compiled.get('content_revision'),
                        'binding_hash': compiled.get('binding_hash'),
                        'visual_edits': deepcopy(compiled.get('visual_edits') or []),
                        'previews': deepcopy(output.get('previews') or [])})
    return {'compiled_candidate': deepcopy(compiled), 'preview_candidate': current,
            'render_history': history}
