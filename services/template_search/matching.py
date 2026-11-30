"""Conservative matching from printed template headers to the textbook catalog."""
import re
import unicodedata

from services.curriculum.search_context import curriculum_service

_GRADE = re.compile(r"(?:[一二三四五六七八九十]{1,2}年级|高[一二三]|初[一二三四])")
_FIELDS = ("subject", "textbook_grade", "edition", "volume", "textbook_generation")


def _norm(value: str) -> str:
    return re.sub(r"\s+", "", unicodedata.normalize("NFKC", value)).casefold()


def _label(material, field: str) -> str:
    if field == "subject":
        return material.subject_name
    if field == "textbook_grade":
        return material.grade_name if _GRADE.fullmatch(material.grade_name) else ""
    if field == "edition":
        return material.edition_name
    if field == "volume":
        return material.term_name or (material.grade_name if not _GRADE.fullmatch(material.grade_name) else "")
    return material.dims.get("zxxxjjc", {}).get("name", "")


def _catalog_labels() -> dict[str, set[str]]:
    labels = {field: set() for field in _FIELDS}
    for material in curriculum_service.repo.get_all_materials():
        if material.is_visible:
            for field in _FIELDS:
                if value := _label(material, field):
                    labels[field].add(value)
    return labels


def _specific_hits(compact: str, labels: set[str]) -> list[str]:
    hits = {value for value in labels if _norm(value) in compact}
    return [value for value in hits if not any(_norm(value) != _norm(other)
        and _norm(value) in _norm(other) for other in hits)]


def _compare(field: str, target: str | None, header: str, known: set[str], matched: list[str],
             mismatched: list[str], unknown: list[str], evidence: dict[str, str]) -> None:
    if not target:
        unknown.append(field)
        return
    target_norm, compact = _norm(target), _norm(header)
    hits = _specific_hits(compact, known)
    exact = any(_norm(value) == target_norm for value in hits)
    alternatives = [value for value in hits if _norm(value) != target_norm
                   and target_norm not in _norm(value) and _norm(value) not in target_norm]
    if exact:
        if alternatives:
            unknown.append(field)
        else:
            matched.append(field)
            evidence[field] = target
    elif len(alternatives) == 1:
        mismatched.append(field)
        evidence[field] = f"原卷:{alternatives[0]}；所选:{target}"
    else:
        unknown.append(field)


def match_summary(curriculum, purpose, source_region, target, text, prompt):
    header = "\n".join(text.splitlines()[:12])
    known = _catalog_labels()
    matched, mismatched, unknown, evidence = [], [], [], {}
    target_grade = curriculum.get("textbook_grade") or curriculum.get("grade")
    targets = {"subject": curriculum.get("subject"), "textbook_grade": target_grade,
        "edition": curriculum.get("edition"), "volume": curriculum.get("volume"),
        "textbook_generation": curriculum.get("textbook_generation")}
    for field in _FIELDS:
        _compare(field, targets[field], header, known[field], matched, mismatched, unknown, evidence)
    if curriculum.get("grade_match") == "teacher_selected_unverified":
        evidence["textbook_grade_basis"] = "teacher_selected_target"
    if purpose and purpose in header:
        matched.append("purpose")
        evidence["purpose"] = purpose
    else:
        unknown.append("purpose")
    if source_region:
        (matched if source_region["province_code"] == target["province_code"] else mismatched).append("province")
        (matched if source_region["city_code"] == target["city_code"] else mismatched).append("city")
    else:
        unknown.append("source_region")
    years = re.compile(r"20\d{2}(?:[-–~～至]\d{2,4})?")
    requested = set(years.findall(prompt + " " + purpose))
    observed = set(years.findall(header))
    if requested and observed:
        (matched if requested & observed else mismatched).append("school_year")
    else:
        unknown.append("school_year")
    return {"matched": matched, "mismatched": mismatched, "unknown": unknown, "evidence": evidence,
            "warnings": list(curriculum.get("match_warnings", []))}
