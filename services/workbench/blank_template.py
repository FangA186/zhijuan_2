"""Create blank-template artifacts through the shared reference-layout renderer."""
from pathlib import Path

from services.template_search.storage import TemplateFileStore
from .reference_layout_content import blank_content
from .reference_layout_renderer import LayoutRenderError, render_reference_template
from .reference_layout_docx_source import resolve_trusted_source_docx
from .structures import validate_structure


def _record(value):
    if not isinstance(value, dict): return None
    if isinstance(value.get("layout"), dict): return value
    return {"status": value.get("status"), "version": value.get("version"),
        "layout_hash": value.get("layout_hash"), "source_sha256": value.get("source_sha256"),
        "layout": {"pages": value.get("pages") or []},
        "question_bindings": value.get("question_bindings") or [],
        "header_bindings": value.get("header_bindings") or [],
        "material_group_bindings": value.get("material_group_bindings") or [],
        "structure_version": value.get("structure_version"),
        "preview_scale": value.get("preview_scale")}


def render_blank_artifacts(structure, reference_layout, *, preview=False, source_bundle=None):
    validate_structure(structure)
    reference_layout = _record(reference_layout)
    if not reference_layout:
        raise ValueError("缺少参考版式；未生成默认排版模板")
    source_docx = resolve_trusted_source_docx(reference_layout, source_bundle,
        template_id=structure.get("template_id")) if not preview else None
    return render_reference_template(reference_layout,
        blank_content(structure, reference_layout, preview=preview), source_docx=source_docx,
        preview=preview)


def blank_docx(structure, reference_layout, *, preview=False, source_bundle=None):
    return render_blank_artifacts(structure, reference_layout, preview=preview, source_bundle=source_bundle)[0]


def store_blank_files(structure, root: str | Path | None = None, *,
                      reference_layout=None, preview=False, source_bundle=None):
    data, pdf, fit_report = render_blank_artifacts(structure, reference_layout,
        preview=preview, source_bundle=source_bundle)
    store, template_id = TemplateFileStore(root), structure["template_id"]
    kind = "layout_preview" if fit_report["status"] == "PREVIEW" else "blank"
    base = "版式预览" if kind == "layout_preview" else "空白模板"
    files = [{**store.save(template_id, f"{base}.docx", data), "kind": kind, "version": structure["version"]},
        {**store.save(template_id, f"{base}.pdf", pdf), "kind": kind, "version": structure["version"]}]
    return files, fit_report


def try_store_blank_files(structure, reference_layout, *, preview=False, source_bundle=None):
    try:
        return store_blank_files(structure, reference_layout=reference_layout,
            preview=preview, source_bundle=source_bundle)
    except LayoutRenderError as exc:
        return [], exc.fit_report
    except ValueError as exc:
        return [], {"status": "UNSUPPORTED", "accepted": False, "page_count": 0,
                    "overflow": [], "issues": [{"code": "LAYOUT_UNAVAILABLE", "message": str(exc)}]}
    except (RuntimeError, TimeoutError, OSError) as exc:
        return [], {"status": "UNSUPPORTED", "accepted": False, "page_count": 0,
                    "overflow": [], "issues": [{"code": "LAYOUT_CONVERSION_FAILED",
                        "message": type(exc).__name__}]}
