"""FastAPI Main Application for Zhijuan Hermes Service."""
from __future__ import annotations
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from .settings import settings
from .health import router as health_router
from .routes.workbench_setup_routes import router as setup_router
from .routes.web_material_routes import router as web_material_router
from .routes.local_reference_routes import router as local_reference_router
from .routes.exams import router as exams_router
from .routes.curriculum import router as curriculum_router
from .routes.raw_api_routes import router as raw_api_router
from .routes.template_search_routes import router as template_search_router
from .routes.template_document_routes import router as template_document_router
from .routes.template_file_preview_routes import router as template_file_preview_router
from .routes.workbench_structure_repair_routes import router as workbench_structure_repair_router
from .routes.workbench_revision_routes import router as workbench_revision_router
from .routes.workbench_routes import router as workbench_router
from .routes.workbench_listening_audio_routes import router as workbench_listening_audio_router
from .routes.workbench_answer_template_routes import router as answer_template_router
from .routes.workbench_supplementary_routes import router as workbench_supplementary_router
from .routes.workbench_live_routes import router as workbench_live_router
from .routes.workbench_control_routes import router as workbench_control_router
from .routes.workbench_plan_resume_routes import router as workbench_plan_resume_router
from .routes.workbench_native_binding_routes import router as workbench_native_binding_router
from .routes.workbench_guidance_routes import router as workbench_guidance_router
from .routes.workbench_layout_routes import router as workbench_layout_router
from .routes.workbench_layout_candidate_routes import router as workbench_layout_candidate_router
from .routes.workbench_draft_routes import router as workbench_draft_router
from .routes.workbench_draft_delivery_routes import router as workbench_draft_delivery_router

app = FastAPI(
    title=settings.app_title,
    version=settings.app_version,
    description="知卷 Hermes AI 原创命题后端服务",
)

from services.public_errors.fastapi import install_public_error_handlers
install_public_error_handlers(app)
from .routes.presentation_routes import router as presentation_router
app.include_router(presentation_router)
from .routes.presentation_material_routes import router as presentation_material_router
app.include_router(presentation_material_router)
from .routes.material_understanding_routes import router as understanding_router
app.include_router(understanding_router)

# Enable CORS for frontend workbench
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
    expose_headers=["ETag", "Content-Disposition", "X-Bundle-Id", "X-Bundle-Sha256"],
)

app.include_router(health_router)
app.include_router(setup_router)
app.include_router(local_reference_router)
app.include_router(web_material_router)
app.include_router(exams_router)
app.include_router(curriculum_router)
app.include_router(raw_api_router)
app.include_router(template_search_router)
app.include_router(template_document_router)
app.include_router(template_file_preview_router)
app.include_router(workbench_router)
app.include_router(workbench_listening_audio_router)
app.include_router(workbench_supplementary_router)
app.include_router(answer_template_router)
app.include_router(workbench_live_router)
app.include_router(workbench_control_router)
app.include_router(workbench_plan_resume_router)
app.include_router(workbench_native_binding_router)
app.include_router(workbench_structure_repair_router)
app.include_router(workbench_revision_router)
from .routes.workbench_requirements_routes import router as workbench_requirements_router
from .routes.workbench_planning_repair_routes import router as workbench_planning_repair_router
app.include_router(workbench_planning_repair_router)
app.include_router(workbench_requirements_router)
app.include_router(workbench_guidance_router)
app.include_router(workbench_layout_router)
app.include_router(workbench_layout_candidate_router)
app.include_router(workbench_draft_router)
app.include_router(workbench_draft_delivery_router)
from .routes.workbench_draft_layout_routes import router as workbench_draft_layout_router
app.include_router(workbench_draft_layout_router)
from .routes.workbench_paper_header_routes import router as workbench_paper_header_router
app.include_router(workbench_paper_header_router)

@app.get("/")
def root():
    return {
        "message": "知卷 Hermes AI 原创命题服务就绪",
        "docs_url": "/docs",
        "version": settings.app_version,
    }

if __name__ == "__main__":
    import uvicorn
    uvicorn.run("services.api.main:app", host=settings.host, port=settings.port, reload=True)

from .routes.workbench_draft_diagram_routes import router as draft_diagram_router
app.include_router(draft_diagram_router)
from .routes.workbench_word_layout_route import router as workbench_word_layout_router
app.include_router(workbench_word_layout_router)
from .routes.workbench_batch_routes import router as workbench_batch_router
app.include_router(workbench_batch_router)
from .routes.workbench_batch_run_routes import router as workbench_batch_run_router
app.include_router(workbench_batch_run_router)
from .routes.workbench_batch_review_routes import router as workbench_batch_review_router
app.include_router(workbench_batch_review_router)
from .routes.workbench_paper_list_routes import router as workbench_paper_list_router
app.include_router(workbench_paper_list_router)
from .routes.auth_routes import router as teacher_auth_router
app.include_router(teacher_auth_router)
from .routes.wechat_auth_routes import router as wechat_auth_router
app.include_router(wechat_auth_router)
from .routes.wechat_avatar_routes import router as wechat_avatar_router
app.include_router(wechat_avatar_router)
