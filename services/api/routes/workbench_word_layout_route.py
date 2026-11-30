"""Interactive AI Word layout adjustment and reset routes (Option 2B)."""
from typing import Literal

from fastapi import APIRouter, Depends, Header, HTTPException
from pydantic import BaseModel, ConfigDict, Field, StrictBool

from services.draft_first.canonical_student_word import current_scoring
from services.draft_first.draft_word_preview import _native_source, draft_word_preview
from services.draft_first.layout_override_store import reset_layout_override, save_layout_override
from services.draft_first.repository import DraftRepository
from services.word_layout_agent.runner import run_word_layout_agent
from services.workbench.repository import WorkbenchConflict
from .exam_activity_routes import local_teacher

router = APIRouter(prefix='/v1/workbench', dependencies=[Depends(local_teacher)])


class WordLayoutEditRequest(BaseModel):
    model_config = ConfigDict(extra='forbid')
    target_version: int = Field(ge=1)
    content_revision: int = Field(ge=1)
    mode: Literal['teacher_edit', 'auto_review'] = 'teacher_edit'
    instruction: str = Field(default='', max_length=2000)
    authorize_model: StrictBool


class WordLayoutResetRequest(BaseModel):
    model_config = ConfigDict(extra='forbid')
    target_version: int = Field(ge=1)


def _key(key):
    if not key or len(key) > 200:
        raise HTTPException(422, '需要有效Idempotency-Key')
    return key


def _load_layout_context(repo, sid, revision):
    with repo.psycopg.connect(repo.dsn) as conn, conn.transaction():
        conn.execute('SET TRANSACTION ISOLATION LEVEL REPEATABLE READ, READ ONLY')
        _, version, state = repo._session(conn, sid)
        spec, cur_rev, scoring_rev = repo._draft(conn, sid)
        if not cur_rev:
            raise ValueError('请先生成试卷内容。')
        if cur_rev != revision:
            raise WorkbenchConflict('初稿已更新，请刷新后重试。')
        content = repo._public_content(repo._content(conn, sid, revision))
        score_row = conn.execute(
            'SELECT plan FROM draft_first_scoring_revisions WHERE session_id=%s AND revision=%s',
            (sid, scoring_rev),
        ).fetchone() if scoring_rev else None
    scoring = current_scoring(score_row[0] if score_row else None, revision)
    return version, state, spec, content, scoring, scoring_rev or 0


@router.post('/sessions/{sid}/layout-ai-edit')
def edit_word_layout(sid: str, body: WordLayoutEditRequest,
                     key: str | None = Header(None, alias='Idempotency-Key')):
    idem = _key(key)
    if body.authorize_model is not True:
        raise HTTPException(422, 'AI 版式调整需要明确允许调用模型')
    if body.mode == 'teacher_edit' and not body.instruction.strip():
        raise HTTPException(422, '请填写要调整的版式指令')
    repo = DraftRepository()
    try:
        version, state, spec, content, scoring, scoring_rev = _load_layout_context(repo, sid, body.content_revision)
        if version != body.target_version:
            raise WorkbenchConflict('会话已更新，请刷新后重试。')
        working_docx = draft_word_preview(repo, sid, body.content_revision)
        source_docx = _native_source(state, spec) or working_docx
    except WorkbenchConflict as exc:
        raise HTTPException(409, str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc

    res = run_word_layout_agent(
        source_docx, working_docx, content, spec,
        mode=body.mode, instruction=body.instruction.strip(), scoring=scoring,
        task_ref=f'layout-edit:{sid[:12]}:{idem[:16]}',
        include_source_pages=(body.mode == 'auto_review'),
    )
    if res['status'] == 'UNKNOWN':
        raise HTTPException(503, '版式调整状态待核对，未自动重发，请刷新后再试。')
    if res['status'] == 'FAILED':
        raise HTTPException(422, res.get('summary') or 'AI 版式调整未完成，已保留当前版式。')
    if res['changed']:
        try:
            save_layout_override(
                repo, sid, body.target_version, body.content_revision, scoring_rev,
                res['docx'], res['summary'], key=idem,
            )
        except WorkbenchConflict as exc:
            raise HTTPException(409, str(exc)) from exc
    return {
        'layout_edit': {
            'status': res['status'],
            'changed': res['changed'],
            'summary': res['summary'],
            'applied_changes': res.get('applied_changes') or [],
            'issues': res.get('issues') or [],
        },
        **repo.paper(sid),
    }


@router.post('/sessions/{sid}/layout-ai-reset')
def reset_word_layout(sid: str, body: WordLayoutResetRequest,
                      key: str | None = Header(None, alias='Idempotency-Key')):
    idem = _key(key)
    repo = DraftRepository()
    try:
        reset_layout_override(repo, sid, body.target_version, key=idem)
    except WorkbenchConflict as exc:
        raise HTTPException(409, str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc
    return repo.paper(sid)
