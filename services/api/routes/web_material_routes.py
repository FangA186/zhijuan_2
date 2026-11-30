"""Teacher-requested public source lookup, independent of reference-paper search."""
from io import BytesIO
import re
from uuid import UUID
from docx import Document
from fastapi import APIRouter, Depends, HTTPException, Response
from pydantic import BaseModel, ConfigDict, Field
from .local_reference_routes import local_library
from services.web_materials import provider, receipts

router = APIRouter(prefix="/v1/workbench/sessions/{sid}/web-materials", dependencies=[Depends(local_library)])


class Lookup(BaseModel):
    model_config = ConfigDict(extra="forbid")
    operation: provider.Operation
    value: str = Field(min_length=1, max_length=8192)
    request_id: UUID


@router.post("")
def lookup(sid: UUID, body: Lookup):
    session, key = str(sid), str(body.request_id)
    try:
        value = provider.checked_value(body.operation, body.value)
        prior = receipts.reserve(session,key,body.operation,value)
        if prior is not None:
            return {"items": prior["items"], "request_id": key}
        try:
            items, billable = provider.call(body.operation,value)
        except provider.ToolFailure as exc:
            receipts.finish(session,key,"UNKNOWN" if exc.uncertain else "FAILED",
                            {"message": str(exc), "http_status": exc.status,
                             "estimated_cost_milli_cny": None if exc.uncertain else 0})
            raise
        receipts.finish(session,key,"APPLIED",{"items": items, "estimated_cost_milli_cny": 5 if billable else 0})
        return {"items": items, "request_id": key}
    except provider.ToolFailure as exc:
        raise HTTPException(exc.status,str(exc)) from exc


@router.get("/{request_id}/sources/{index}")
def material(sid: UUID, request_id: UUID, index: int):
    try:
        item = receipts.selected(str(sid),str(request_id),index)
    except provider.ToolFailure as exc:
        raise HTTPException(exc.status,str(exc)) from exc
    doc = Document()
    clean = lambda s: re.sub(r"[\x00-\x08\x0b\x0c\x0e-\x1f\ufffe\uffff]", "", s)
    doc.add_heading(clean(item["title"]), 1)
    doc.add_paragraph("公开网页资料 · " + clean(item["url"]))
    if item["date"]:
        doc.add_paragraph("网页标注日期：" + clean(item["date"]))
    doc.add_paragraph(clean(item["text"]))
    out = BytesIO()
    doc.save(out)
    return Response(out.getvalue(), media_type="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
                    headers={"Cache-Control": "no-store"})
