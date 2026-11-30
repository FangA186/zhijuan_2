"""Rewrite q31 (printed 28) public text to the frozen source task shapes.

Content only; versioned through QuestionService.update_candidate; no model calls,
no structure/binding changes. Lines are budgeted to the frame widths and then
verified by the real renderer (ink-in-frame check).
"""
import json
from pathlib import Path
from tools.local_runtime_config import load_dotenv

load_dotenv()
from services.exam.question_service import QuestionService

r = Path(__file__).parent
sid = '4b2e0aa7-7229-5295-8274-9a63b08f084a'

material = ['28.（22分）数据里的家乡',
            '家乡的变化写在数据里，也写在一代代人的接续奋斗中。',
            '某班围绕“变化与不变”开展主题探究，请你参与。']
task1 = ['任务一：从数据看发展',
         '两组数据记录着家乡的发展，也留下始终不变的追求。',
         '变',
         '某市五年发展主要指标',
         '节选',
         '◆全市森林覆盖率由',
         '31%提高到46%。',
         '◆居民人均可支配收入',
         '倍增。',
         '不变',
         '从解决温饱到全面小康，',
         '从脱贫攻坚到乡村振兴，',
         '当地党委政府始终把群众',
         '冷暖放在心上，为民服务',
         '初心未改。',
         '说明数据变化的原因（4分），并分析“不变”的依据（4分）。']
task2 = ['任务二：从出行看发展',
         '家乡把交通建设与产业发展、生态保护结合起来，走出了一条高质量发展之路。',
         '“便民之路”：新开的城际公交连通城区与乡镇，票价降低，班次加密，',
         '群众就医、上学、务工更方便。',
         '“产业之路”：现代农业园依托冷链物流把农产品销往外地，',
         '村民在家门口实现就业增收。',
         '“绿色之路”：沿河绿道保留湿地和古树，串联公园与社区，',
         '成为市民休闲健身的好去处。',
         '结合材料，概括家乡铺就高质量发展之路的做法。（6分）']
task3 = ['任务三：在行动中成长',
         '青春的成长需要规划，也需要脚踏实地的行动。',
         '请结合自身实际，完成下面的成长行动卡。（8分）',
         '我的成长行动卡',
         '“问题区”',
         '请任选一项，描述自己目前的一个具体困难。',
         '◎抗挫能力 ◎学习动力',
         '◎创新思维',
         '◎情绪调节',
         '◎时间管理',
         '◎生活习惯',
         '我的困难',
         '“改进区”',
         '请针对上述困难写出改进办法。（要求：具体可行，',
         '体现积极向上。）',
         '我的做法']

groups = {'q31': material, 'q31.1': task1, 'q31.2': task2, 'q31.3': task3}
candidate = next(c for c in QuestionService.list_candidates(sid) if c['public'].get('local_id') == 'q31')
public = candidate['public']
by_id = {public['local_id']: public, **{child['local_id']: child for child in public['children']}}

changed = []
for local_id, lines in groups.items():
    if len(by_id[local_id]['prompt']) != len(lines):
        raise SystemExit(f'{local_id}: frame count {len(by_id[local_id]["prompt"])} != {len(lines)}')
    if any(block['text'] != text for block, text in zip(by_id[local_id]['prompt'], lines)):
        changed.append(local_id)
if not changed:
    print('already rewritten')
    raise SystemExit(0)
for local_id, lines in groups.items():
    for block, text in zip(by_id[local_id]['prompt'], lines):
        block['text'] = text
saved = QuestionService.update_candidate(candidate, sid, if_match=candidate['edit_revision'])
receipt = {'local_id': 'q31', 'edit_revision': saved['edit_revision'], 'rewritten': changed}
r.joinpath('yunnan-q31-rewrite-revisions.json').write_text(json.dumps([receipt], ensure_ascii=False, indent=2))
print(json.dumps(receipt, ensure_ascii=False))
