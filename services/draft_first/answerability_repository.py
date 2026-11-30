"""Require a current completed review before releasing a changed on-paper draft."""
from .author_answer_spaces import AnswerabilityError, answerability_scope, verify_evidence
from .paper_delivery import has_separate_answer_sheet


def require_answerability(conn, sid, paper, spec):
    if has_separate_answer_sheet(spec):
        return
    generation = conn.execute(
        "SELECT snapshot->'response_evidence' FROM generation_jobs "
        "WHERE snapshot->>'session_id'=%s AND snapshot->>'job_kind'='draft_generation' "
        "AND snapshot->>'status'='COMPLETED' ORDER BY (snapshot->>'created_at')::timestamptz DESC LIMIT 1",
        (sid,)).fetchone()
    evidence = generation[0] if generation else None
    if not evidence:
        return  # Historical versions are already frozen under their original policy.
    scope = answerability_scope(paper, spec)
    row = conn.execute(
        "SELECT report->'response_evidence' FROM draft_first_reviews "
        "WHERE session_id=%s AND content_revision=%s AND report ? 'response_evidence' "
        "ORDER BY created_at DESC LIMIT 1", (sid, paper['revision'])).fetchone()
    if row:
        evidence = row[0]
    try:
        verify_evidence(paper, scope, evidence)
    except AnswerabilityError as exc:
        raise ValueError(exc.guidance) from exc


def response_review_report(request, report):
    scope = request.get('answerability')
    if not scope:
        return report
    from .author_answer_spaces import response_evidence
    paper = request['document']
    evidence = response_evidence(paper, scope, report, require_pass=False)
    report = {key: value for key, value in report.items() if key != 'response_checks'}
    issues = list(report['issues'])
    status = report['status']
    for row in evidence['checks']:
        if row['status'] == 'PASS':
            continue
        if status != 'FAIL':
            status = row['status']
        issues.append({'issue_id': 'answerability:' + row['node_id'], 'severity': 'MAJOR',
                       'node_ids': [row['node_id']], 'message': '作答位置需核对',
                       'evidence': row['evidence'], 'suggestion': '修改该题的作答方式或可用空间后重新检查。'})
    return {**report, 'status': status, 'issues': issues, 'response_evidence': evidence}
