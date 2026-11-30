"""Map a completed template into the existing ExamSpec section fields."""
from services.exam.template_structure import SCORING_ONLY_KIND

SECTION_TOPIC_LIMIT = 30


def _section_topics(section, topics):
    """A section lists its own targets when they are in scope, else the shared scope.

    The ExamSpec section field is a bounded view (30 items); the complete scope
    still travels once in ``taught_scope`` so nothing is lost to the planner.
    """
    scoped = [topic for topic in topics if isinstance(topic, str) and topic]
    targets = []
    for slot in section.get("slots") or []:
        topic = slot.get("target_topic") if isinstance(slot, dict) else None
        if isinstance(topic, str) and topic and topic in scoped:
            targets.append(topic)
    unique = list(dict.fromkeys(targets))
    return (unique or scoped)[:SECTION_TOPIC_LIMIT]


def _sections(template: dict, topics: list[str]) -> list[dict]:
    return [{"id": s["section_id"], "title": s["title"], "question_type": s["question_type"],
        "count": len(s.get("item_scores_x100") or [s.get("total_score_x100", 0)]),
        "score_each_x100": (s.get("item_scores_x100") or [s.get("total_score_x100", 0)])[0],
        "item_scores_x100": s.get("item_scores_x100") or [s.get("total_score_x100", 0)],
        "total_score_x100": sum(s.get("item_scores_x100") or [s.get("total_score_x100", 0)]),
        "topics": _section_topics(s, topics)} for s in template["structure"]["sections"]
        if s["question_type"] != SCORING_ONLY_KIND]
