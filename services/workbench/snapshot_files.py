"""File URLs and preview projections for the workbench snapshot."""
import copy
from .source_reference_groups import preview_assets


def _files(data, task_job=None):
    files = []
    for item in data["files"]:
        file = dict(item); file.pop("storage_key", None)
        from .generated_file_projection import current_native_draft
        if current_native_draft(file, data, task_job): file['current_native_draft'] = True
        if file.get('source_purpose') == 'supplementary':
            file.pop('structure_status', None)
        if file.get("kind") == "original" and file.get('source_purpose') != 'supplementary':
            structure = data["state"].get("structure") or {}
            file["structure_status"] = "READY" if (file.get("template_id")
                and file.get("template_id") == structure.get("template_id")) else "RECEIVED"
            if (task_job and task_job.get("job_kind") == "template_parse"
                    and not (task_job.get('native_bootstrap') or task_job.get('semantic_rebind'))
                    and task_job.get("workbench_session_id") == data["session_id"]
                    and task_job.get("template_id") == file.get("template_id")):
                status = task_job.get("status")
                if status == "QUEUED": file["structure_status"] = "RECEIVED"
                elif status in {"RUNNING", "PAUSED"}: file["structure_status"] = "PARSING"
                elif status == "RECONCILING": file["structure_status"] = "RECONCILING"
                elif status in {"FAILED", "CANCELLED", "PARTIAL_FAILED"}: file["structure_status"] = "FAILED"
        url = (f"/v1/workbench/sessions/{data['session_id']}/files/{file['id']}"
            if file.get("kind") == "generated" else
            f"/v1/exams/templates/{file['template_id']}/assets/{file['id']}")
        file["download_url"] = url
        if file["media_type"] == "application/pdf" or file["media_type"].startswith("image/"):
            file["preview_url"] = url
        if file["media_type"] == "application/vnd.openxmlformats-officedocument.wordprocessingml.document":
            from .generated_file_projection import generated_pdf_for_word
            pdf = generated_pdf_for_word(file, data, task_job)
            if pdf: file["preview_url"] = f"/v1/workbench/sessions/{data['session_id']}/files/{pdf['id']}"
            elif file.get("kind") == "blank":
                b_pdf = next((asset for asset in data["files"] if asset.get("kind") == "blank"
                    and asset.get("template_id") == file.get("template_id")
                    and asset.get("media_type") == "application/pdf"), None)
                if b_pdf: file["preview_url"] = f"/v1/exams/templates/{b_pdf['template_id']}/assets/{b_pdf['id']}"
            elif file.get("kind") != "generated":
                from services.template_documents.repository import TemplateDocumentRepository
                bundle = TemplateDocumentRepository().get_source_bundle(file["template_id"])
                source = next((asset for asset in preview_assets(bundle)
                    if asset.get("role") == "document_pdf" and asset.get("source_asset_id") == file["id"]), None)
                if source: file["preview_url"] = f"/v1/exams/templates/{file['template_id']}/assets/{source['asset_id']}"
        files.append(file)
    from services.draft_first.diagram_projection import figure_files
    files.extend(figure_files(data["session_id"], {k: v for k, v in data["state"].get("draft_diagram_assets", {}).items()
        if k in data["state"].get("draft_current_figure_ids", [])}))
    return files
