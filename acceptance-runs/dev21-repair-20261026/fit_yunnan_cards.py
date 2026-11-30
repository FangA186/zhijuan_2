"""Fit q25 card/label text into the frozen source line frames (content edits only).

Versioned through QuestionService.update_candidate with if_match; no model calls,
no binding/frame changes, no structure changes.
"""
import json
from pathlib import Path
from tools.local_runtime_config import load_dotenv

load_dotenv()
from services.exam.question_service import QuestionService

r = Path(__file__).parent
sid = '4b2e0aa7-7229-5295-8274-9a63b08f084a'
receipt_path = r / 'yunnan-card-fit-revisions.json'
receipts = json.loads(receipt_path.read_text()) if receipt_path.exists() else []

wanted = {
    2: '手艺传承',
    9: '整理图文，向更多人',
    10: '介绍家乡手艺。',
    11: '文明生活',
    19: '送暖',
    20: '创新传播',
}
labels = ['标题', '标题', '标题']

candidate = next(c for c in QuestionService.list_candidates(sid) if c['public'].get('local_id') == 'q25')
public = candidate['public']
prompt = public['prompt']
changed = [i for i, text in wanted.items() if prompt[i]['text'] != text]
label_changed = [c for c, text in zip(public['children'], labels) if c['prompt'][0]['text'] != text]
if not changed and not label_changed:
    print('already fitted', receipts[-1] if receipts else None)
    raise SystemExit(0)
for i, text in wanted.items():
    prompt[i]['text'] = text
for child, text in zip(public['children'], labels):
    child['prompt'][0]['text'] = text
saved = QuestionService.update_candidate(candidate, sid, if_match=candidate['edit_revision'])
receipts.append({'local_id': 'q25', 'edit_revision': saved['edit_revision'],
                 'prompt_indexes': changed, 'labels': len(label_changed)})
receipt_path.write_text(json.dumps(receipts, ensure_ascii=False, indent=2))
print(json.dumps(receipts[-1], ensure_ascii=False))
