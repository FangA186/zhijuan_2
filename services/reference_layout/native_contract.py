"""Strict author contract derived from source geometry, with no source wording."""
QUESTION_SKILLS = {
    1: '三选一字音辨析', 2: '三选一字形辨析', 3: '三选一词语分类',
    4: '语境选词，三组选项', 5: '句式衔接，三组选项', 6: '三选一修辞辨析',
    7: '三选一朗读重音，需用约定强调标记', 8: '三选一名称与用途匹配',
    9: '句子内四个拼音词，字数2/2/3/2，学生只见拼音与空格',
    10: '三年级适龄古诗积累填空，原生文字留空，句子完整可核验',
    11: '原创短文中心句抄写', 12: '依原创短文填写五列上下框思维导图',
    13: '原创短文词语理解，两小题含三选一', 14: '摘句并分析表达效果',
    15: '仿写原创短文句子', 16: '三则新材料理解，四选一',
    17: '三条新材料相关正误判断', 18: '结合新漫画判断观点并说明理由',
    19: '依据新材料评价表补全两项行动计划', 20: '四条实践行为判断，保留是/否空方框'}


def build_contract(model):
    properties, brief_slots = {}, []
    for slot in model['slots']:
        if slot['fixed_response_rule']:
            continue
        items = []
        for length in slot['lengths']:
            items.append({'type': 'string', 'maxLength': max(length + 3, 6),
                          'minLength': 0 if length == 0 else 1})
        properties[slot['id']] = {'type': 'array', 'prefixItems': items,
            'minItems': len(items), 'maxItems': len(items), 'items': False}
        brief_slots.append({'slot_id': slot['id'], 'question': slot['question'],
            'part_target_lengths': slot['lengths'], 'max_lengths': [v['maxLength'] for v in items]})
    text = {'type': 'string', 'minLength': 1, 'maxLength': 32}
    fixed_array = lambda count, item: {'type': 'array', 'items': item, 'minItems': count, 'maxItems': count}
    pinyin = {'type': 'object', 'properties': {
        f'pinyin_{i+1}': fixed_array(count, {'type': 'string', 'minLength': 1, 'maxLength': 10})
        for i, count in enumerate([2, 2, 3, 2])},
        'required': [f'pinyin_{i}' for i in range(1, 5)], 'additionalProperties': False}
    assets = {'type': 'object', 'properties': {'pinyin': pinyin,
        'mind_map': {'type': 'object', 'properties': {
            'upper': fixed_array(5, {'type': 'string', 'maxLength': 14}),
            'lower': fixed_array(5, {'type': 'string', 'maxLength': 8})},
            'required': ['upper', 'lower'], 'additionalProperties': False},
        'dialogue': {'type': 'object', 'properties': {'left': text, 'right': text},
            'required': ['left', 'right'], 'additionalProperties': False}},
        'required': ['pinyin', 'mind_map', 'dialogue'], 'additionalProperties': False}
    schema = {'$schema': 'https://json-schema.org/draft/2020-12/schema', 'type': 'object',
        'properties': {'slots': {'type': 'object', 'properties': properties,
            'required': list(properties), 'additionalProperties': False}, 'assets': assets,
            'teacher_answers': {'type': 'object', 'properties': {
                str(i): {'type': 'string', 'minLength': 1, 'maxLength': 1800} for i in range(1, 21)},
                'required': [str(i) for i in range(1, 21)], 'additionalProperties': False}},
        'required': ['slots', 'assets', 'teacher_answers'], 'additionalProperties': False}
    brief = {'grade': '小学三年级', 'subject': '语文', 'source_sha256': model['source_sha256'],
        'skills_by_question': QUESTION_SKILLS, 'slots': brief_slots,
        'instructions': ['全卷原创；不提供也不得猜测旧题与旧答案。',
            'b000为新卷标题、b001学科年级；b002/b033/b036/b040为章节标题。',
            'b035为拼音嵌句五段文字，中间依次插四个新拼音图；五段拼接必须语义连贯。',
            'b042为新原创阅读短文；b038/b039为诗句积累；b059/b062为新主题两则材料；b064为材料三评价表。',
            '沿用20题题型次序与段落数量，题号须与slots对应；选项前缀保留A/B/C(/D)。',
            '尽量贴近part_target_lengths；包含标点、空白与答题线，不超过max_lengths。',
            '表格合并结构固定，所有有字格子均须提供新内容；星级为新材料数据。',
            'mind_map上下各五格，其中须留待学生填写的空格；勿把教师答案画入学生图。',
            'dialogue是新漫画两人各一句话，必须与18题及新材料对应。',
            'teacher_answers仅作独立教师文件；学生slots/assets禁止答案、解析或评分说明。',
            '拼音用带声调拉丁字母，不含汉字；目标汉字只写teacher_answers.9。',
            '若需强调加点/重读，在文本中用【】包住目标词；编译器将转成原生加点/粗体。']}
    return schema, brief
