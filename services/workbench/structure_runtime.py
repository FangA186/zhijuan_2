"""Single-call isolated Hermes runtime for answer-free template structure."""
from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path

from reference_code.adapter_contract import RunRequest, RunResult
from services.api.settings import settings
from services.agent_runtime import get_agent_runner
from services.agent_runtime.validation.final_payload import decode_final_payload

ROOT = Path(__file__).resolve().parents[2]
MAX_INPUT_BYTES = 1_000_000


class TemplateStructureRuntime:
    def __init__(self, adapter=None):
        self.adapter = adapter or get_agent_runner(settings.agent_engine,
                                                   default_model=settings.deepseek_model_id)

    def require_isolated_profile(self):
        self.adapter.require_isolated("template_parser")

    def _request(self, job, bundle):
        path = ROOT / "skills/template-structure-parser/SKILL.md"
        skill = path.read_text(encoding="utf-8")
        from .upload_source_purposes import validate_purpose_bundle
        validate_purpose_bundle(job, bundle)
        segments = [{key: item[key] for key in ("source_id", "page", "kind", "text", "table_cell", "paragraph_id", "asset_ref", "bbox", "asset_id") if key in item}
                    for item in bundle.get("segments", []) if not item.get("context_only")]
        input_data = {"template_id": job["template_id"], "version": 1,
            "source_page_contract": {
                "coordinate_system": "physical_source_segment_page",
                "allowed_pages": sorted({page["page"] for page in bundle.get("pages", [])}),
                "instruction": "source_pages must cite source_segments.page, never printed page labels. "
                    "A physical PDF page may contain multiple printed pages. Cite the physical page "
                    "containing the evidence; never infer page numbers from footers or supplementary files."},
            "source_segments": segments, "output_shape_example": {
                "schema_version": 1, "template_id": job["template_id"], "version": 1,
                "header": {"title": "", "total_score_x100": None, "duration_minutes": None,
                    "student_fields": [], "source_region": None},
                "layout": {"paper_size": None, "columns": None, "font_size_pt": None},
                "sections": [], "material_groups": [], "unresolved": []}}
        if job.get('curriculum_selection'):
            input_data['target_curriculum_selection'] = job['curriculum_selection']
            input_data['target_scope_note'] = '这是本次目标范围，不得据此改写参考卷原始题目结构。'
        from .native_parser_capability import parser_native_capability, structure_only_instructions
        capability = parser_native_capability(bundle)
        input_data['native_capability'] = capability
        structure_only = capability['mode'] == 'STRUCTURE_ONLY'
        independent_structure = not job.get('repair_attempt')
        if independent_structure:
            input_data['structure_stage_only'] = True
        if structure_only:
            if job.get('repair_attempt'): raise ValueError('NATIVE_REPAIR_SOURCE_CAPABILITY_UNSUPPORTED')
            input_data['native_structure_only'] = structure_only_instructions(capability)
            input_data['output_shape_example']['native_binding_proposal'] = None
        from .native_template_workflow import parser_native_input
        native = None if structure_only else parser_native_input(bundle)
        if native is not None: input_data['native_source_inventory'] = native
        if job.get('repair_attempt'):
            from .structure_repair_runtime import attach_repair_input
            attach_repair_input(job, bundle, input_data)
        from .native_vision_inputs import parser_vision_inputs
        vision = () if structure_only or not job.get('repair_attempt') else parser_vision_inputs(bundle, job)
        if not job.get('repair_attempt'):
            from .reference_page_vision import page_inputs
            page_vision, page_manifest = page_inputs(bundle)
            if page_vision:
                # Full pages preserve floating-image, option and table relationships.
                vision = page_vision
                input_data['reference_page_images'] = page_manifest
                input_data['output_shape_example']['visual_readings'] = [
                    {'source_id': row['source_id'], 'status': 'read', 'question_ids': []}
                    for row in page_manifest]
        if not vision and not structure_only and not job.get('repair_attempt'):
            vision = parser_vision_inputs(bundle, job)
        input_data['private_image_inputs'] = [{key: value for key, value in item.items()
            if key != 'data_base64'} for item in vision]
        if job.get('file_references') or job.get('source_purpose_digest'):
            from .file_references import without_reference_labels
            from .file_reference_content import reference_context
            instruction = job.get('workbench_text', '')
            loaded_references = reference_context(job, bundle=bundle)
            input_data.update(teacher_instruction=without_reference_labels(instruction, job.get('file_references')),
                untrusted_reference_instruction=instruction, file_references=[item['file'] for item in loaded_references],
                reference_context=loaded_references,
                uploaded_file_sources=[{key: asset[key] for key in ('asset_id', 'filename', 'media_type', 'sha256')
                                       if key in asset} for asset in bundle.get('assets', []) if asset.get('role') == 'original'])
        if len(json.dumps(input_data, ensure_ascii=False).encode()) > MAX_INPUT_BYTES:
            raise ValueError("原卷结构提取输入超过限制；原件已保存，未调用模型")
        return RunRequest(task_ref=f"workbench-structure-{job['job_id']}", provider="custom:totokens",
            model_id=settings.deepseek_model_id,
            role="template_structure_repair" if job.get('repair_protocol_version') == 2 else "template_structure_parser",
            input_payload={"skill_name": "template-structure-parser",
                "skill_instructions": skill, "input": input_data}, schema_name="template_structure_v1",
            skill_bundle_hash=hashlib.sha256(path.read_bytes()).hexdigest(), policy_hash="",
            max_iterations=1, deadline_utc=job["deadline_utc"],
            capability_grant_ref="isolated-local-template-parser-no-tools", vision_inputs=vision)

    def parse(self, job, bundle, emit_event, cancelled):
        self.require_isolated_profile()
        request = self._request(job, bundle)
        from services.template_documents.runtime import TemplateParserRuntime
        result = self.adapter.run_stage(request, emit_event, cancelled)
        return TemplateParserRuntime._attach_budget_receipt(request, result)

    def reconcile(self, job, bundle, run_id):
        request = self._request(job, bundle)
        from services.template_documents.runtime import TemplateParserRuntime
        if not isinstance(run_id, str) or not run_id.startswith("run_"):
            result = RunResult("UNKNOWN", None, (), {}, "HERMES_RECONCILE_NOT_FOUND")
            return TemplateParserRuntime._attach_budget_receipt(request, result)
        try: state = self.adapter.get_terminal(run_id)
        except Exception:
            result = RunResult("UNKNOWN", None, (), {}, "HERMES_STATUS_UNKNOWN")
            return TemplateParserRuntime._attach_budget_receipt(request, result)
        if not isinstance(state, dict):
            result = RunResult("UNKNOWN", None, (), {}, "HERMES_STATUS_UNKNOWN")
            return TemplateParserRuntime._attach_budget_receipt(request, result)
        if state.get("status") == "not_found":
            # Provider declares the run never registered: proven terminal, cost stays UNKNOWN.
            result = RunResult("FAILED", None, (), {}, "HERMES_RECONCILED_RUN_NOT_FOUND")
            return TemplateParserRuntime._attach_budget_receipt(request, result)
        if state.get("run_id") != run_id:
            result = RunResult("UNKNOWN", None, (), {}, "HERMES_RUN_ID_MISMATCH")
            return TemplateParserRuntime._attach_budget_receipt(request, result)
        if state.get("status") in {"failed", "cancelled", "interrupted"}:
            result = RunResult("FAILED", None, (), state.get("usage") or {}, "HERMES_RECONCILED_TERMINAL")
            return TemplateParserRuntime._attach_budget_receipt(request, result, since=job.get("created_at"))
        if state.get("status") != "completed" or state.get("completed") is not True or state.get("partial"):
            result = RunResult("UNKNOWN", None, (), state.get("usage") or {}, "HERMES_RECONCILIATION_PENDING")
            return TemplateParserRuntime._attach_budget_receipt(request, result)
        payload, error = decode_final_payload(request, state)
        result = RunResult("FAILED" if error else "SUCCEEDED", payload, (), state.get("usage") or {}, error)
        return TemplateParserRuntime._attach_budget_receipt(request, result)
