"""Local-teacher metadata search and on-demand single paper retrieval."""
from pathlib import Path

from fastapi import APIRouter, Depends, HTTPException, Query, Request, Response

from services.workbench.local_reference_catalog import catalogue, media_type, read_entry, search
from .exam_activity_routes import local_teacher


def local_library(request: Request):
    local_teacher(request)
    if request.url.hostname not in {"localhost", "127.0.0.1", "::1", "testserver"} or (
            request.headers.get("sec-fetch-site") == "cross-site"):
        raise HTTPException(403, "试卷库仅供本机访问")


router = APIRouter(prefix="/v1/workbench/reference-library", dependencies=[Depends(local_library)])



@router.get("")
def list_papers(root: str = "", folder: str = "", q: str = Query("", max_length=160),
                offset: int = Query(0, ge=0), year: str = "", subject: str = "", region: str = ""):
    return search(catalogue(), root, folder, q, offset, year=year, subject=subject, region=region)


@router.get("/{paper_id}")
def get_paper(paper_id: str):
    entry = catalogue().get(paper_id)
    if not entry:
        raise HTTPException(404, "试卷已移出，请重新搜索")
    try:
        data = read_entry(entry, Path.home() / "Desktop")
    except OSError as exc:
        raise HTTPException(409, "试卷已移动、修改或无法读取，请稍后重新搜索") from exc
    return Response(data, media_type=media_type(entry.parts[-1]),
                    headers={"Cache-Control": "no-store", "X-Content-Type-Options": "nosniff"})
