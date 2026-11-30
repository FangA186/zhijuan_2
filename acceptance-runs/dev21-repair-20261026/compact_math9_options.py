from services.api.settings import settings
from services.exam.question_service import QuestionService
sid='0a541003-528a-5507-ac83-2b9c2d27ffdc'
c=next(q for q in QuestionService.list_candidates(sid) if q['public']['local_id']=='q10')
for o,t in zip(c['public']['options'],['直径是弦','弦都是直径','半径是弦','切线有两交点'],strict=True):o['content'][0]['text']=t
saved=QuestionService.update_candidate(c,sid,if_match=c['edit_revision'])
print('Saved bounded four-option row',saved['edit_revision'])
