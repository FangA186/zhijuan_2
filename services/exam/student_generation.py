"""Bounded student draft generation; no answer-producing role can be dispatched."""
from copy import deepcopy
import json

from .generation_context import ROOT, GenerationFailure, final_group_design, public_leaf_skeleton
from .listening_policy import requires_listening_script
from .student_generation_checks import validate_student
from .student_generation_input import author_spec, author_slot, author_revision
from .student_generation_skeleton import apply_shape
from services.agent_runtime.validation.schema_validator import validate_student_candidate
from services.diagram_assets import materialize_public_candidate


def _input(ctx):
    slot = author_slot(final_group_design(ctx.slot))
    public = public_leaf_skeleton(slot, ctx.local_id)
    if slot['kind'] == 'material_group':
        group_id = slot['material_group_id']
        public.update(score_x100=0, material_ids=[group_id], material_group_id=group_id,
            children=[public_leaf_skeleton(child, f'{ctx.local_id}.{index}', group_id)
                      for index, child in enumerate(slot['child_slots'], 1)])
        public['prompt'] = [{'type': 'text', 'text': '创作所需共享材料；保留允许引用的真实作品并注明出处。'}]
    public = apply_shape(public, slot)
    return {'stage': ctx.spec['stage'], 'subject': ctx.spec['subject_label'],
            'spec': author_spec(ctx.spec), 'slot': slot, 'local_id': ctx.local_id,
            'teacher_requirements': ctx.spec.get('additional_prompt', ''),
            'same_paper_questions': ctx.same_paper, 'output_skeleton': {'public': public},
            'generation_mode': 'student_only',
            'source_format_instruction': 'native_printed_score_parts表示该段多部分分值，必须按顺序在对应问法后写出（N分），数组整数100代表1分，不能合并或遗漏。严格遵守native_text_format：拼音位只写拼音，单字位只写一个汉字，连线与抄写标题保持相同题型。native_blank_grid是空白书写格：汉字格原样使用空格线条spec，不能换成图画或答案；拼音格syllables必须与paired_path处公开拼音列表逐项一致，纸面拼音在格外印一次，格内留空。不得使用emoji代替题图。native_content_requirements的max_characters是硬上限：按去首尾空白后的字符数计算，标点、数字、字母都计入，超出1个字符也会被拒绝；空间不足时必须缩写或拆分到相邻组件，不得删除组件或改动component_path。native_text_frame给出该组件在纸面上的真实框：CJK字符按2个半角单位计，字母数字标点按1计，文本必须在框宽内折行且不超过框高允许的行数，超出会被拒绝（NATIVE_TEXT_OVERFLOW）；空间不足时先缩写，绝不放宽框或删除组件。',
            **({'shared_choice_instruction': '共享字库只在父题指定prompt位置各写一个不同的字/词。每个子题options必须按shared_choice_bank.option_ids顺序完整复制这些字词，逐字相同且不带序号；不得删选项或另造选项。纸面将共享字库印一次并保留原圈号，子题仅印图片与作答空白。'} if slot.get('shared_choice_bank') else {}),
            **({'native_student_contract': True} if slot.get('native_content_requirements') or any(
                c.get('native_content_requirements') for c in slot.get('child_slots',[])) else {}),
            **({'material_group_instruction': '材料组 prompt 的每个元素对应原卷的一段材料，必须是学生直接阅读的完整段落（通常多句）：不得把一句话拆成多个元素，也不得把多段合成一个；长度应接近该组件的 max_characters。不得出现“命题者/命题人/以下为……拟写/提示/解析/答案/评分标准”等出题或批改用语，也不得说明材料是怎样生成的。'} if slot['kind'] == 'material_group' else {}),
            'curriculum_instruction': '如有curriculum_selection，必须按catalogue将knowledge_ids映射到教材及章节；仅允许已勾选叶节点，父级partial不代表全单元。所有已选教材都属于本卷范围，不能只使用spec.material_id所指的第一本；它只是考试对象的兼容标识。不得把目录名称当成已读取的教材全文。',
            'score_unit': 'score_x100为百分之一分；100=1分。',
            'source_task_instruction': 'required_task=translation的组件必须要求翻译，不能改成比较/简答。请在该题干直接引用材料中一个完整、简短的英文句子，要求译成中文；字数上限不足时可用“译：”引导。不能仅写“翻译画线句”而未提供可识别的句子。保留冻结组件数，不要翻译题目答案。',
            'output_schema': json.loads((ROOT / 'contracts/student-candidate.schema.json').read_text())}


def generate_student(ctx, reference_text, previous_questions, revision_request):
    ctx.student_only = True
    slots = [ctx.slot, *ctx.slot.get('child_slots', [])]
    if any(requires_listening_script(slot) for slot in slots):
        from .listening_material import generate_material
        ctx.teacher_listening_source = generate_material(ctx)
    def has_private(value):
        if isinstance(value, dict):
            return bool(set(value) & {'private', 'answers', 'solution', 'rubric', 'correct_option_ids',
                                      'teacher_answers', 'listening_script'}) or any(has_private(v) for v in value.values())
        return isinstance(value, list) and any(has_private(v) for v in value)
    if has_private(revision_request):
        raise GenerationFailure('FAILED', 'STUDENT_REVISION_PRIVATE_CONTEXT_FORBIDDEN', phase='author')
    feedback = author_revision(revision_request)
    base_revision = ctx.slot['question_revision_id']
    for attempt in range(3):
        if attempt:
            ctx.reserve_repair()
            ctx.slot['question_revision_id'] = f'{base_revision}:repair:{attempt}'
        payload = _input(ctx)
        if ctx.slot.get('native_inline_sequence'):
            payload['inline_passage_instruction']='native_inline_sequence是纸面真实排列顺序。父题标记inline_fragment的prompt是短文片段，可在句子中间断开；与子题response_blank交错后才组成完整连贯短文。父题片段绝不自行写①②、____或题号空格；题号与空格由排版器在对应子题位置插入。逐个空格核对上下文与共享选项或词库，确保可作答。'
        if getattr(ctx,'teacher_listening_source',None):
            from .listening_policy import listening_script_transcript
            payload['teacher_listening_source'] = listening_script_transcript(ctx.teacher_listening_source)
            payload['listening_instruction'] = '依据这份新创作教师朗读材料编写听力题。学生public只能出现作答要求和题目/选项，绝不能包含对话、独白、朗读稿或答案。'
        if feedback:
            # Only checks from this mode may be passed back; no rejected private output.
            payload['revision_request'] = feedback
        error = None
        try:
            candidate = ctx.run('author', payload, 'student_candidate')
        except GenerationFailure as exc:
            if exc.status != 'FAILED' or not str(exc).startswith('HERMES_OUTPUT_INVALID') or exc.payload is None:
                raise
            candidate, error = {}, str(exc)
        try:
            validate_student_candidate(candidate)
            candidate = materialize_public_candidate(candidate)
        except ValueError as exc:
            from .student_generation_diagnostics import public_generation_error
            error = error or public_generation_error(exc)
        validation = validate_student(candidate, ctx.slot, ctx.spec, ctx.local_id,
                                      previous_questions, reference_text, error)
        if getattr(ctx,'teacher_listening_source',None) and candidate.get('public'):
            from .listening_policy import script_leaked_in_public
            if script_leaked_in_public(ctx.teacher_listening_source,candidate['public']):
                raise GenerationFailure('FAILED','LISTENING_MATERIAL_LEAKED_IN_PUBLIC',phase='author')
        if not error:
            ctx.checkpoint(candidate, validation)
        if validation['overall_status'] == 'FAIL':
            if attempt < 2:
                feedback = {'checks': validation['rule_checks'],
                            'instruction': '修正失败检查，保持冻结题数、题型、分值和范围，仅返回public。'}
                continue
            raise GenerationFailure('FAILED', 'STUDENT_CHECKS_FAILED:REPAIR_EXHAUSTED', phase='author')
        return {'candidate': candidate, 'validation': validation, 'usage': ctx.usage}
