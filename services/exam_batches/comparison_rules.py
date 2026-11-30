"""Pure comparison rules for parallel-paper draft and scoring checks."""
from .dedup_summary import normalize_public_text

_TEMPLATE_BOILERPLATE = frozenset({
    normalize_public_text(s) for s in (
        '单项选择题', '多项选择题', '填空题', '解答题', '阅读理解', '写作', '注意事项', '本卷共',
    )
})


def _jaccard_bigrams(a: str, b: str) -> float:
    if len(a) < 4 or len(b) < 4:
        return 1.0 if a and a == b else 0.0
    sa = {a[i:i + 2] for i in range(len(a) - 1)}
    sb = {b[i:i + 2] for i in range(len(b) - 1)}
    union = sa | sb
    return (len(sa & sb) / len(union)) if union else 0.0


def _verdict(findings: list[dict]) -> str:
    if any(f['severity'] == 'FAIL' for f in findings):
        return 'FAIL'
    if any(f['severity'] == 'REVIEW' for f in findings):
        return 'REVIEW'
    return 'PASS'


def compare_draft_papers(papers: list[dict], blueprint: dict | None) -> tuple[str, list[dict]]:
    findings = []
    whitelist = {
        normalize_public_text(str(m.get('text') if isinstance(m, dict) else m))
        for m in ((blueprint or {}).get('shared_materials') or []) if m
    }
    expected_slots = len((blueprint or {}).get('slots') or [])
    for paper in papers:
        qs = paper['questions']
        if expected_slots and len(qs) != expected_slots:
            findings.append({
                'code': 'SLOT_COUNT_MISMATCH', 'severity': 'FAIL',
                'item_id': paper['item_id'], 'child_session_id': paper['child_session_id'],
                'paper_title': paper['title'], 'question_label': None, 'node_id': None,
                'reason': f'「{paper["title"]}」题数为 {len(qs)}，与共享蓝图 {expected_slots} 槽位不符',
            })
    for i in range(len(papers)):
        for j in range(i + 1, len(papers)):
            pa, pb = papers[i], papers[j]
            for qa in pa['questions']:
                na = qa['normalized']
                if not na or na in _TEMPLATE_BOILERPLATE or na in whitelist:
                    continue
                for qb in pb['questions']:
                    nb = qb['normalized']
                    if not nb or nb in _TEMPLATE_BOILERPLATE or nb in whitelist:
                        continue
                    sim = 1.0 if na == nb else _jaccard_bigrams(na, nb)
                    if sim >= 0.72:
                        kind = '实质重题' if sim >= 0.92 else '疑似近似改写'
                        findings.append({
                            'code': 'DUPLICATE_QUESTION' if sim >= 0.92 else 'NEAR_DUPLICATE_QUESTION',
                            'severity': 'REVIEW',
                            'item_id': pb['item_id'], 'child_session_id': pb['child_session_id'],
                            'paper_title': pb['title'], 'question_label': qb['number_label'], 'node_id': qb['node_id'],
                            'peer_paper_title': pa['title'], 'peer_question_label': qa['number_label'],
                            'similarity': round(sim, 2),
                            'reason': f'{kind}：{pa["title"]} 第 {qa["number_label"]} 题与 {pb["title"]} 第 {qb["number_label"]} 题高度相似',
                        })
            for idx in range(min(len(pa['questions']), len(pb['questions']))):
                la, lb = pa['questions'][idx]['char_len'], pb['questions'][idx]['char_len']
                if min(la, lb) >= 8 and max(la, lb) >= min(la, lb) * 2.5 and abs(la - lb) >= 24:
                    findings.append({
                        'code': 'WORKLOAD_DISPARITY', 'severity': 'REVIEW',
                        'item_id': pb['item_id'], 'child_session_id': pb['child_session_id'],
                        'paper_title': pb['title'], 'question_label': pb['questions'][idx]['number_label'],
                        'node_id': pb['questions'][idx]['node_id'],
                        'reason': f'作答负担差异：{pa["title"]} 第 {pa["questions"][idx]["number_label"]} 题与 {pb["title"]} 第 {pb["questions"][idx]["number_label"]} 题篇幅差异显著（{la} 字 vs {lb} 字）',
                    })
    return _verdict(findings), findings


def compare_scoring_papers(papers: list[dict], blueprint: dict | None) -> tuple[str, list[dict]]:
    findings = []
    bp = blueprint or {}
    target_total = bp.get('target_total_score_x100')
    hard_constraint = bool(bp.get('scoring_hard_constraint'))
    slots = bp.get('slots') or []
    for paper in papers:
        plan = paper.get('scoring_plan')
        if not plan or plan.get('status') == 'NOT_APPLICABLE':
            continue
        q_items = [it for it in (plan.get('items') or []) if it.get('kind') == 'question' and it.get('contributes_to_maximum', True)]
        total = sum(it.get('points_x100') or 0 for it in q_items)
        if type(target_total) is int and target_total > 0 and total != target_total:
            findings.append({
                'code': 'TOTAL_SCORE_MISMATCH', 'severity': 'FAIL',
                'item_id': paper['item_id'], 'child_session_id': paper['child_session_id'],
                'paper_title': paper['title'], 'question_label': None, 'node_id': None,
                'reason': f'「{paper["title"]}」总分 {total / 100:g} 分与蓝图确认总分 {target_total / 100:g} 分不符',
            })
        for idx, slot in enumerate(slots):
            if idx >= len(q_items):
                break
            pts = q_items[idx].get('points_x100')
            hard_s, sugg_s = slot.get('hard_score_x100'), slot.get('suggested_score_x100')
            if hard_s is not None and pts != hard_s:
                findings.append({
                    'code': 'SLOT_HARD_SCORE_MISMATCH', 'severity': 'FAIL',
                    'item_id': paper['item_id'], 'child_session_id': paper['child_session_id'],
                    'paper_title': paper['title'], 'question_label': str(idx + 1),
                    'node_id': (q_items[idx].get('owner_node_ids') or [None])[0],
                    'reason': f'「{paper["title"]}」第 {idx + 1} 题分值 {pts / 100 if pts else 0:g} 分违反蓝图硬约束 {hard_s / 100:g} 分',
                })
            elif sugg_s is not None and pts != sugg_s:
                sev = 'FAIL' if hard_constraint else 'REVIEW'
                findings.append({
                    'code': 'SLOT_SUGGESTED_SCORE_DEVIATION', 'severity': sev,
                    'item_id': paper['item_id'], 'child_session_id': paper['child_session_id'],
                    'paper_title': paper['title'], 'question_label': str(idx + 1),
                    'node_id': (q_items[idx].get('owner_node_ids') or [None])[0],
                    'reason': f'「{paper["title"]}」第 {idx + 1} 题分值 {pts / 100 if pts else 0:g} 分偏离蓝图建议 {sugg_s / 100:g} 分',
                })
    return _verdict(findings), findings
