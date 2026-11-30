"""Render verified exam scaffolding from frozen facts, independently of AI-owned prose."""
import re
from decimal import Decimal


def exam_captions(paragraphs, manifest, structure, context):
    from .native_model import NS
    result, part, section = {}, '', None
    sections = structure.get('sections', [])
    sample = []
    for entry in manifest['entries']:
        pid = entry['paragraph_id']
        text = ''.join(paragraphs[pid].xpath('.//w:t/text()', namespaces=NS)).strip()
        compact = re.sub(r'\s+', '', text)
        if re.match(r'^例[:：]', compact) and part.endswith('听力'): sample = [pid]
        elif sample:
            sample.append(pid)
            if re.fullmatch(r'答案是[A-D][。.]?', compact):
                if len(sample) > 4: raise ValueError('NATIVE_LISTENING_EXAMPLE_UNBOUNDED')
                result.update({key: '' for key in sample}); sample = []
        heading = re.fullmatch(r'(第[一二三四五六七八九十]+部分)\s*([^（(]+)[（(]共[两二三四五六七八九十]+节，满分(\d+)分[）)]', text)
        subsection = re.fullmatch(r'(第[一二三四五六七八九十]+节)[（(](?:共(\d+)小题，每小题([\d.]+)分，)?满分(\d+)分[）)]', compact)
        if heading:
            part = heading[1]+' '+heading[2].strip()
            matching = [s for s in sections if s['title'].startswith(part)]
            if not matching or sum(s['score_x100'] for s in matching) != int(heading[3])*100:
                raise ValueError('NATIVE_PART_CAPTION_SCORE_MISMATCH')
            result[pid] = text
        elif subsection:
            matching = [s for s in sections if s['title'] == part+' '+subsection[1]]
            if len(matching)!=1 or matching[0]['score_x100'] != int(subsection[4])*100:
                raise ValueError('NATIVE_SECTION_CAPTION_SCORE_MISMATCH')
            section = matching[0]
            def leaves(nodes):
                return [leaf for q in nodes for leaf in (leaves(q['children']) if q.get('children') else [q])]
            questions = leaves(section['questions'])
            if subsection[2] and (len(questions)!=int(subsection[2]) or any(
                    q['score_x100']!=int(Decimal(subsection[3])*100) for q in questions)):
                raise ValueError('NATIVE_SECTION_CAPTION_COUNT_MISMATCH')
            result[pid] = text
        elif compact == context.get('context/subject_label'):
            result[pid] = context['context/subject_label']
        elif re.fullmatch(r'本试题卷共\d+页。时量\d+分钟。满分\d+分。', compact):
            result[pid] = f"时量{context['context/duration_minutes']}分钟。满分{context['context/total_score']}分。"
        elif re.fullmatch(r'[1-6][、．.]?(?:答题前，考生先将自己的姓名、准考证号写在答题卡和本试题卷上，并认真核对条形码上的姓名、准考证号和相关信息；|选择题部分请按题号用2B铅笔填涂方框，修改时用橡皮擦干净，不留痕迹；|非选择题部分请按题号用0.5毫米黑色墨水签字笔书写，否则作答无效；|在草稿纸、试题卷上作答无效；|请勿折叠答题卡，保持字体工整、笔迹清晰、卡面清洁；|答题卡上不得使用涂改液、涂改胶和贴纸。)', compact):
            result[pid] = text
        elif compact.startswith('听下面') and compact.endswith('每段对话读两遍。'):
            result[pid] = text
        elif compact.startswith('听下面') and compact.endswith('每段对话或独白读两遍。'):
            result[pid] = text
        elif re.fullmatch(r'听第\d+段材料，回答第\d+(?:至|、)\d+题。', compact):
            numbers = re.findall(r'\d+', compact)
            first, last = int(numbers[1]), int(numbers[2])
            ids = {'q'+str(i) for i in range(first, last+1)}
            if not any(set(g.get('question_ids', [])) == ids for g in structure.get('material_groups', [])):
                raise ValueError('NATIVE_LISTENING_RANGE_UNPROVEN')
            result[pid] = text
        elif section and section['title'].endswith('综合技能 第二节'):
            if compact == '要求：': result[pid] = text
            elif compact == '1．文中须包含图示中已给提示信息，并结合自身实际，至少再增加一条其他信息；': result[pid] = text
            elif compact == '2．不得出现真实人名、校名和地名；': result[pid] = text
            elif compact == '3．开头已给出，不计入总词数。': result[pid] = '3．词数80左右，语句通顺，书写工整。'
    return result
