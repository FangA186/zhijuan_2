"""Derive browse facets from explicit filename labels and nearby collection metadata."""
import re
import unicodedata
from dataclasses import dataclass
from pathlib import Path

from services.regions import list_regions

UNKNOWN = "未标明"
YEAR = r"(?:19|20)\d{2}"
YEAR_RANGE = re.compile(rf"{YEAR}\s*年?\s*[-—–~～至到]\s*{YEAR}")
PROVINCES = tuple(re.sub(r"(?:维吾尔自治区|壮族自治区|回族自治区|自治区|省|市)$", "", p["name"])
                  for p in list_regions()["provinces"])
JOINT = {"陕晋青宁": ("陕西", "山西", "青海", "宁夏"), "黑吉辽蒙": ("黑龙江", "吉林", "辽宁", "内蒙古")}
NATIONAL = re.compile(r"全国(?:[新甲乙一二三123IVⅠⅡⅢ]*卷|新课标)|新课标|新高考|大纲[版卷]|[甲乙]卷")
SUBJECTS = ("语文", "数学", "英语", "物理", "化学", "生物", "政治", "历史", "地理", "日语", "俄语", "技术")


@dataclass(frozen=True)
class Classification:
    year: str
    subject: str
    regions: tuple[str, ...]


def exam_year(label):
    # Dates at the endpoints of collection ranges describe the collection, not the exam.
    label = YEAR_RANGE.sub("", label)
    years = set(re.findall(rf"(?<!\d)({YEAR})(?!\d)", label))
    return next(iter(years)) if len(years) == 1 else ""


def exam_subject(label):
    for subject in SUBJECTS:
        if subject in label:
            return subject
    if "理综" in label or "理科综合" in label:
        return "理综"
    if "文综" in label or "文科综合" in label:
        return "文综"
    return "语文" if "作文" in label else ""


def provinces(label):
    names = [p for p in PROVINCES if p in label]
    for joint, group in JOINT.items():
        if joint in label:
            names.extend(group)
    return tuple(dict.fromkeys(names))


def classify(root, parts):
    labels = [unicodedata.normalize("NFKC", label) for label in (Path(parts[-1]).stem, *reversed(parts[:-1]))]
    year = next((y for label in [*labels, root] if (y := exam_year(label))), UNKNOWN)
    subject = next((s for label in labels if (s := exam_subject(label))), UNKNOWN)
    regions = next((names for label in labels if (names := provinces(label))), ())
    # Collection titles contain “全国高考真题大合集” even for provincial papers.
    is_national = any(NATIONAL.search(label.split("《")[0]) for label in labels)
    if not regions and any(re.search(r"[一二三ⅠⅡⅢIV]+卷", label) for label in labels):
        is_national = True
    if is_national:
        regions += ("全国卷",)
    return Classification(year, subject, regions or (UNKNOWN,))
