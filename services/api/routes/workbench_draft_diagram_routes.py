"""Read only public generated figures owned by the current local teacher session."""
from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import Response
from .exam_activity_routes import local_teacher
from services.draft_first.repository import DraftRepository
from services.draft_first.diagram_projection import read_figure
from services.template_search.storage import TemplateFileStore

router = APIRouter(prefix='/v1/workbench', dependencies=[Depends(local_teacher)])

@router.get('/sessions/{sid}/draft-diagrams/{asset_id}')
def diagram(sid: str, asset_id: str):
    repo = DraftRepository()
    with repo.psycopg.connect(repo.dsn) as conn:
        state = repo._session(conn, sid)[2]
        _, revision, _ = repo._draft(conn, sid)
        if not revision:
            raise HTTPException(404, '当前试卷尚无配图')
        content = repo._content(conn, sid, revision)
    raw = read_figure(content, state.get('draft_diagram_assets', {}), asset_id, TemplateFileStore())
    return Response(raw, media_type='image/png', headers={'Cache-Control': 'private, no-cache',
                    'X-Content-Type-Options': 'nosniff'})
