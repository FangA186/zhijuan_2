"""Freeze teacher delivery choices against this session's uploaded sources."""
from copy import deepcopy


PAPER_ONLY = 'paper_only'
PAPER_ANSWER_NOTICE = '请在本试卷的相应位置作答。'
ANSWER_SHEET_KINDS = {'answer_sheet_docx', 'answer_sheet_pdf'}
DELIVERY_FIELDS = {'mode', 'answer_template_id', 'combined_reference_id'}


def delivery_mode(spec):
    return (spec.get('paper_delivery') or {}).get('mode', 'separate')


def has_separate_answer_sheet(spec):
    return delivery_mode(spec) not in {'combined', PAPER_ONLY}


def answer_sheet_template(spec):
    return (spec.get('paper_delivery') or {}).get('answer_template') if has_separate_answer_sheet(spec) else None


def normalize_paper_only(values):
    """Drop stale selections for the other modes before saving or freezing values."""
    delivery = values.get('paper_delivery')
    if isinstance(delivery, dict) and set(delivery) <= DELIVERY_FIELDS and delivery.get('mode') == PAPER_ONLY:
        values['paper_delivery'] = {'mode': PAPER_ONLY, 'answer_template_id': None, 'combined_reference_id': None}


def freeze_delivery(session, values, structure):
    value = values.get('paper_delivery')
    if value is None:
        value = {'mode': 'separate', 'answer_template_id': None, 'combined_reference_id': None}
    if not isinstance(value, dict) or set(value) - DELIVERY_FIELDS:
        raise ValueError('试卷与答题卡设置无效')
    mode = value.get('mode', 'separate')
    if mode not in ('separate', 'combined', PAPER_ONLY):
        raise ValueError('请选择作答方式')
    template = None
    if mode == 'combined':
        source = next((f for f in session.get('files', []) if f.get('id') == value.get('combined_reference_id')
                       and f.get('kind') == 'original' and f.get('source_purpose') in {None, 'template'}
                       and f.get('template_id') == structure.get('template_id') and f.get('status') == 'READY'), None)
        if not source:
            raise ValueError('题卡合一需要上传并读取本会话的题卡合一参考卷，再确认使用该文件')
    elif mode == 'separate' and value.get('answer_template_id'):
        template = session['state'].get('answer_sheet_template')
        if not template or template['asset_id'] != value['answer_template_id']:
            raise ValueError('答题卡模板已变化，请重新确认当前会话上传的文件')
    return {'mode': mode, 'combined_reference_id': value.get('combined_reference_id') if mode == 'combined' else None,
            'answer_template': deepcopy(template) if template else None}


def assert_combined_layout(spec, selected):
    if delivery_mode(spec) == 'combined':
        source = spec.get('layout_preferences', {}).get('source')
        if source == 'standard_draft_v1' or not selected:
            raise ValueError('题卡合一必须采用上传参考卷的版式，不能直接按标准排版定稿')

# Historical API aliases for explicit compatibility callers.
from .legacy_response_validation import validate_on_paper_answers as validate_on_paper_answers
validate_combined_answers = validate_on_paper_answers
