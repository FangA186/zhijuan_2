"""Trusted teacher-intent guards shared by existing workbench execution."""
import re


def explicit_undo(text):
    return _need_explicit('undo', text)

_EXPLICIT = {"plan": r"规划|生成蓝图|开始规划", "confirm_plan": r"确认.{0,8}(蓝图|规划)|按此蓝图",
    "generate": r"生成.{0,8}(试卷|试题|出卷)|开始出题|开始生成", "review": r"审核|复核|检查试卷",
    "history_restore": r"恢复|调取|打开历史", "export": r"导出|下载", "undo": r"撤销|回退|还原上一步"}
_CURRENT_ONLY = {"update_spec", "update_question", "plan", "confirm_plan", "generate", "review", "export"}
_SESSION_GENERATION_REASON = "当前独立会话尚未接通命题规格、规划与出卷流程。"


def _need_explicit(operation, text):
    pattern = _EXPLICIT.get(operation)
    if operation == "undo" and re.search(r"(?:不|别|不要|无需).{0,4}(?:撤销|回退|还原)", text): return False
    return pattern is None or bool(re.search(pattern, text))


def _requires_current(operation, args):
    return operation in _CURRENT_ONLY or (operation == "history_restore" and not args.get("session_id"))


