"""Role→skill mapping and loading (engine-neutral).

The mapping is business configuration, independent of Hermes or dsh; the loader
still points at `services.hermes_adapter.skills_loader` while that shared utility
is being relocated into this neutral module.
"""
from __future__ import annotations

from services.hermes_adapter.skills_loader import HermesSkill, load_skill

ROLE_SKILL: dict[str, str] = {
    "layout_visual_reviewer": "layout-visual-reviewer",
    "word_layout_editor": "word-layout-editor",
    'material_understanding': 'material-understanding',
    'error_explainer': 'error-explainer',
    'scope_prefill': 'scope-prefill',
    'listening_material': 'listening-material-author',
    "requirements_interpreter": "requirements-interpreter",
    "requirements_reviewer": "requirements-reviewer",
    "planner_repair": "planner-repair",
    "student_author": "student-question-author",
    "planner": "exam-planner",
    "author": "question-author",
    "solver": "blind-solver",
    "reviewer": "question-reviewer",
    "exam_reviewer": "exam-reviewer",
    "template_search": "template-search",
    "template_parser": "template-parser",
    "template_structure_parser": "template-structure-parser",
    "template_structure_repair": "template-structure-parser",
    "template_semantic_rebind": "template-semantic-rebind",
    "workbench_command": "workbench-command",
    "draft_author": "draft-author", "material_image_reader": "material-image-reader", "answer_layout_reader": "answer-layout-reader", "style_advisor": "style-advisor",
    "paper_editor": "paper-editor",
    "scoring_planner": "scoring-planner",
    "paper_reviewer": "paper-reviewer",
    "draft_layout_mapper": "draft-layout-mapper", "answer_author": "answer-author",
}


def skill_for_role(role: str) -> HermesSkill:
    try:
        return load_skill(ROLE_SKILL[role])
    except KeyError:
        raise ValueError(f"Unsupported role: {role}") from None
