"""One authorized paper correction through existing versioned editing service; no model calls."""
import copy
import json
from pathlib import Path

from services.api.settings import settings
from services.api.repositories import PostgresJobRepository
from services.exam.question_service import QuestionService
from services.hermes_adapter.schema_validator import validate_candidate

JOB = 'c7441066-a61b-4c5d-8886-c6a5de2190e7'
EXAM = 'bc1153eb-9fb8-5cdd-aad7-cf849c598478'
ROOT = Path(__file__).parent


def text(value):
    return [{'type': 'text', 'text': value}]


def free_answer(local_id, answer, points):
    return {'local_question_id': local_id, 'answer_kind': 'free_text',
            'correct_option_ids': [], 'accepted_answers': [{'value': answer, 'format': 'text', 'conditions': ''}], 'solution': text(answer),
            'scoring_mode': 'additive', 'partial_score_x100': 0,
            'rubric': [{'id': f'r{i}', 'description': description, 'score_x100': score,
                        'acceptable_variants': []} for i, (description, score) in enumerate(points, 1)]}


def corrected_classical(candidate):
    value = copy.deepcopy(candidate)
    public = value['public']
    material = public['prompt'][0]['text'].split('【材料三】')[0].rstrip()
    assert '谢太傅寒雪日内集，与儿女讲论文义。' in material
    material = material.replace('谢太傅寒雪日内集，与儿女讲论文义。',
                                '谢太傅寒雪日内集与儿女讲论文义（此句未加标点）')
    public['prompt'] = text(material)
    children = public['children']
    assert [q['score_x100'] for q in children] == [400, 500, 200, 200]
    children[0]['prompt'] = text('①解释“期行”中“期”和“相委而去”中“委”的意思。（2分）'
        '②用“/”给下句断句，只断一处：谢太傅寒雪日内集与儿女讲论文义。（1分）'
        '③比较两篇文章，概括谢道韫和陈元方共同体现的一种特点。（1分）')
    children[1]['prompt'] = text('比较《咏雪》和《陈太丘与友期行》，下列理解正确的两项是（多选）。（5分）')
    options = [
        '谢道韫以柳絮比雪，表现出想象力；陈元方指出友人“无信”“无礼”，表现出应对的机智。',
        '两篇文章都只用外貌描写表现儿童的特点，没有通过人物对话刻画人物。',
        '《咏雪》写家庭聚会中的问答，《陈太丘与友期行》写待客时的应答，都展现了儿童的才智。',
        '谢太傅严厉批评了谢道韫的比喻；陈太丘的友人听完元方的话后始终没有惭愧之意。']
    children[1]['options'] = [{'id': f'opt_{letter}', 'content': text(content)}
                              for letter, content in zip('abcd', options)]
    children[2]['prompt'] = text('用现代汉语翻译材料一中的句子：“未若柳絮因风起。”（2分）')
    children[3]['prompt'] = text('用现代汉语翻译材料二中的句子：“友人惭，下车引之。”（2分）')
    answers = value['private']['answers']
    answers[0] = free_answer('q16.1', '期：约定；委：舍弃。断句：谢太傅寒雪日内集/与儿女讲论文义。共同特点：聪慧（机智、有才智）。',
        [('解释“期”为约定', 100), ('解释“委”为舍弃', 100),
         ('在“内集”后断开且只断一处', 100), ('概括聪慧、机智或有才智等共同特点', 100)])
    answers[1].update(correct_option_ids=['opt_a', 'opt_c'], accepted_answers=[],
        solution=text('A、C正确。两篇都借人物语言表现儿童才智；谢太傅大笑乐，友人感到惭愧，B、D不符合原文。'))
    answers[2] = free_answer('q16.3', '不如比作柳絮乘风飞起。',
        [('“未若”译为不如', 100), ('“因风起”译为乘风飞起，句意通顺', 100)])
    answers[3] = free_answer('q16.4', '友人感到惭愧，下车去拉元方。',
        [('“惭”译为感到惭愧', 100), ('“引之”译为拉元方，句意通顺', 100)])
    assert '【材料三】' not in material and '内集，与' not in material
    validate_candidate(value)
    return value


def corrected_poetry(candidate):
    value = copy.deepcopy(candidate)
    material = value['public']['prompt'][0]['text']
    assert '受降城外月如霜' in material
    value['public']['prompt'][0]['text'] = material.replace('受降城外月如霜', '受降城外____')
    assert '月如霜' not in json.dumps(value['public'], ensure_ascii=False)
    validate_candidate(value)
    return value


if __name__ == '__main__':
    repo = PostgresJobRepository()
    job = repo.get_by_job_id(JOB)
    assert job['exam_id'] == EXAM and job['status'] == 'COMPLETED'
    rows = {row['slot_id']: row for row in repo.results(JOB)}
    receipt = []
    for slot_id, correct in [('slot_006', corrected_classical), ('slot_007', corrected_poetry)]:
        row = rows[slot_id]
        assert row['revision'] == 1, 'This one-time correction has already been applied'
        updated = correct(row['candidate'])
        saved = QuestionService.update_candidate(updated, EXAM, if_match='"' + row['edit_revision'] + '"')
        receipt.append({'slot_id': slot_id, 'old_revision': row['revision'], 'new_edit_revision': saved['edit_revision']})
    (ROOT / 'question-correction-receipt.json').write_text(json.dumps(receipt, ensure_ascii=False, indent=2))
    print(json.dumps(receipt, ensure_ascii=False))
