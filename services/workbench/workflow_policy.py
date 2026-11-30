"""Pure teacher-intent and missing-input rules for conversational generation."""
import re

_POSITIVE = re.compile(r"(?:生成|出卷|出题|命题|出一份|来一份|做一份).{0,10}(?:试卷|试题|卷子)|(?:开始|继续).{0,6}(?:出卷|出题)|(?:开始|继续)生成.{0,8}(?:试卷|试题|卷子)")
_NEGATIVE = re.compile(r"(?:不要|不想|先别|暂不|先不|不需要|无需|别|不).{0,10}(?:生成|出卷|出题|命题|出一份|来一份).{0,8}(?:试卷|试题|卷子)|(?:不要|不想|不需要|无需|别).{0,4}(?:试卷|试题|卷子)")
_BARE_NEGATIVE = re.compile(r"(?:不要|不想|先别|暂不|先不|不需要|无需|别|不)\s*(?:生成|出卷|出题|命题)(?!\s*(?:音频|声音))")
ACTIVE_STAGES = frozenset({"planning", "generating", "rendering"})


def explicit_generation(text: str) -> bool:
    clauses = re.split(r"[，,。；;！？!?\n]+", text)
    return any(_POSITIVE.search(clause) for clause in clauses) and not negative_generation_request(text)


def negative_generation_request(text: str) -> bool:
    clauses = re.split(r"[，,。；;！？!?\n]+", text)
    return any(_NEGATIVE.search(clause) or _BARE_NEGATIVE.search(clause) for clause in clauses)


def workflow_busy(snapshot: dict) -> bool:
    workflow = snapshot.get("workflow") if isinstance(snapshot, dict) else None
    return isinstance(workflow, dict) and workflow.get("stage") in ACTIVE_STAGES


def missing_requirements(draft: dict, *, confirmed: bool) -> list[str]:
    labels = (("region", "目标省市"), ("stage_year", "年级序号"), ("grade_label", "年级"),
        ("material_id", "教材"), ("module", "册次或单元范围"), ("taught_scope", "本次已学范围"),
        ("purpose", "考试用途"), ("duration_minutes", "考试时长"), ("curriculum_system", "课程标准"))
    missing = [label for key, label in labels if not draft.get(key)]
    scope = draft.get("taught_scope")
    if not isinstance(scope, dict) or not scope.get("topics") or scope.get("scope_confirmed") is not True:
        if "本次已学范围" not in missing: missing.append("本次已学范围")
    if not confirmed: missing.append("确认本会话上传的模板结构")
    return missing


ALLOWED_SPEC_FIELDS = {"curriculum_selection", "title", "region", "stage", "stage_year", "grade_label", "subject_code",
    "subject_label", "textbook", "module", "material_id", "taught_scope", "purpose",
    "usage_context", "duration_minutes", "delivery_mode", "additional_prompt",
    "difficulty_distribution", "output_preferences", "provided_materials", "chinese_config",
    "english_config", "curriculum_system"}
