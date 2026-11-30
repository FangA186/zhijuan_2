"""Bind the uploaded answer-card framework to current public answer identities."""
from copy import deepcopy
from hashlib import sha256
from .answer_tree import answer_nodes
from .runtime import next_request
from .container_binding import compile_container_binding
from .template_inventory import template_inventory
from jsonschema.exceptions import ValidationError
from .artifact_fence import artifact_job_active


class AnswerTemplateUnknown(ValueError):
    pass


def answer_card_content(content):
    result = deepcopy(content)
    result.pop('format', None)
    result['title'] += '答题卡'
    answer_ids = {n['node_id'] for n, _ in answer_nodes(content)}
    keep = {n['node_id'] for n in content['nodes'] if n['kind'] in {'section', 'shared_material'} or n['node_id'] in answer_ids}
    keep.update(n['node_id'] for n in content['nodes'] if n['kind'] in {'option', 'answer_space'} and n['parent_id'] in answer_ids)
    result['nodes'] = [n for n in result['nodes'] if n['node_id'] in keep]
    for node in result['nodes']:
        if node['kind'] in {'question', 'subquestion', 'shared_material'}:
            node['text'] = ''
        if node['kind'] == 'option':
            node['text'] = '□' if node.get('number_label') else '□ ' + node['text']
        if node['kind'] == 'answer_space':
            from .template_answer_space import RULE
            if not any(RULE.fullmatch(line) for line in node['text'].splitlines()):
                node['text'] += '\n' + '\n'.join(['________________'] * 4)
        node['asset'] = None
        node.pop('format', None)
    for node, needs in answer_nodes(content):
        if needs and not any(n['kind'] in {'answer_space', 'option'} and n['parent_id'] == node['node_id'] for n in result['nodes']):
            order = max([n['order'] for n in result['nodes'] if n['parent_id'] == node['node_id']], default=-1) + 1
            result['nodes'].append({'node_id': 'card-space-' + sha256(node['node_id'].encode()).hexdigest()[:16],
                'kind': 'answer_space', 'parent_id': node['node_id'], 'order': order, 'text': '________________',
                'number_label': None, 'asset': None, 'source_refs': []})
    return result


def ensure_answer_binding(job, jobs, runtime, store):
    from .paper_delivery import ANSWER_SHEET_KINDS, answer_sheet_template
    source_ref = answer_sheet_template(job['input']['spec'])
    if not source_ref or not ANSWER_SHEET_KINDS.intersection(job['input']['kinds']):
        return job
    if runtime is None:
        from .runtime import DraftRuntime
        runtime = DraftRuntime()
    source = store.read(source_ref['storage_key'])
    if sha256(source).hexdigest() != source_ref['sha256']:
        raise ValueError('答题卡模板内容已变化，未生成文件')
    content = answer_card_content(job['input']['content'])
    visual = bool(source_ref.get('visual'))
    cached = job.get('answer_card_binding')
    if cached:
        if visual:
            source = store.read(job['answer_card_source']['storage_key'])
        if compile_container_binding(source, content, cached['proposal']) != cached:
            raise ValueError('答题卡绑定已过期')
        return job
    previous, issue = None, None
    for _ in range(3):
        payload = {'source_inventory': template_inventory(source) if not visual else None,
                   'current_sections': [n for n in content['nodes'] if n['parent_id'] is None],
                   'current_answer_spaces': [{'node_id': n['node_id'], 'parent_id': n['parent_id'], 'description': n['text'][:150],
                                             'lines': len(n['text'].splitlines())} for n in content['nodes'] if n['kind'] == 'answer_space'],
                   'purpose': '仅绑定上传答题卡的卷头、栏目、字体和作答框架，不保留旧题目或答案。',
                   'previous_candidate': previous, 'validation_error': issue}
        latest = jobs.get_by_job_id(job['job_id'])
        if latest.get('stop_requested') or latest.get('control_interrupt'):
            raise AnswerTemplateUnknown('答题卡排版已中断，需核对原运行')
        if visual:
            payload = {'source_sha256': source_ref['sha256'], 'page_size_pt': source_ref['visual']['page_size_pt'],
                       'page_count': source_ref['visual']['page_count'], 'current_sections': payload['current_sections'],
                       'previous_candidate': previous, 'validation_error': issue}
        role = 'answer_layout_reader' if visual else 'draft_layout_mapper'
        request = next_request(latest, role, payload)
        job = jobs.replace({**latest, 'active_request': request,
            'attempts': [*latest.get('attempts', []), {'task_ref': request['task_ref'], 'role': role, 'status': 'DISPATCHING'}]}, latest['version'])
        def emit(event):
            if event.get('event') in {'run_admitted', 'hermes_run_admitted'}:
                active = jobs.get_by_job_id(job['job_id'])
                jobs.replace({**active, 'hermes_run_id': event.get('run_id') or event.get('session_id')}, active['version'])
        try:
            result = runtime.run(job, None, None, emit,
                                 lambda: bool(jobs.get_by_job_id(job['job_id']).get('stop_requested')))
        except Exception as exc:
            raise AnswerTemplateUnknown('答题卡模型调用中断，需核对原运行，不自动重发') from exc
        latest = jobs.get_by_job_id(job['job_id'])
        if not artifact_job_active(latest):
            raise AnswerTemplateUnknown('任务已停止；晚到答题卡结果未应用')
        job = jobs.replace({**latest, 'attempts': [*latest['attempts'][:-1], {**latest['attempts'][-1], 'status': result.status}],
            'usage': {**latest.get('usage', {}), request['task_ref']: dict(result.usage)}}, latest['version'])
        if result.status in {'UNKNOWN', 'TIMED_OUT'}:
            raise AnswerTemplateUnknown('答题卡排版运行结果未知，保留原运行，不自动重发')
        if result.status != 'SUCCEEDED':
            raise ValueError('答题卡排版模型未成功：' + str(result.error_code))
        previous = result.payload
        try:
            if visual:
                from .visual_answer_template import build_visual_template
                source, proposal = build_visual_template(source_ref, content, previous)
                compiled = compile_container_binding(source, content, proposal)
            else:
                compiled = compile_container_binding(source, content, previous)
        except (ValueError, KeyError, TypeError, ValidationError) as exc:
            issue = str(exc)
            continue
        generated = store.save('answer-template-render-' + job['session_id'], 'framework.docx', source) if visual else source_ref
        return jobs.replace({**job, 'answer_card_binding': compiled, 'answer_card_source': generated,
                             'answer_choice_columns': previous['choice_columns'] if visual else None}, job['version'])
    raise ValueError('答题卡排版绑定未通过，请检查模板：' + str(issue))


def render_answer_template(data, binding, store, confirmed):
    from .render_template import render_template_docx
    from .word_quality import assert_word_output
    source_ref = data.get('answer_card_source') or data['spec']['paper_delivery']['answer_template']
    source = store.read(source_ref['storage_key'])
    if sha256(source).hexdigest() != source_ref['sha256']:
        raise ValueError('答题卡原件发生变化')
    content = answer_card_content(data['content'])
    spec = {**data['spec'], '_answer_choice_columns': data.get('answer_choice_columns')}
    output = render_template_docx(source, binding, content, spec, data.get('scoring'), {}, store, confirmed=confirmed)
    assert_word_output(source, output, content)
    return output
