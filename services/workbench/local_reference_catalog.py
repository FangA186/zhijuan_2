"""Metadata-only catalogue of the three explicitly selected local collections."""
from dataclasses import dataclass
from hashlib import sha256
from pathlib import Path
from threading import Lock
from time import monotonic
import os
import re
import stat

from .reference_classification import Classification, classify
from services.upload_limits import MAX_FILE_BYTES

ROOT_NAMES = (
    "2026年全国各省高考真题答案及解析（按省份分类）",
    "2026高考试卷（更新中）",
    "《所有全国高考真题大合集》1990-2025",
)
FORMATS = {".pdf", ".doc", ".docx", ".png", ".jpg", ".jpeg"}
MEDIA_TYPES = {
    ".pdf": "application/pdf",
    ".doc": "application/msword",
    ".docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    ".png": "image/png",
    ".jpg": "image/jpeg",
    ".jpeg": "image/jpeg",
}


def media_type(name):
    return MEDIA_TYPES.get(Path(name).suffix.lower(), "application/octet-stream")
EXCLUDED = re.compile(
    r"瑕疵|残缺|残卷|缺页|缺图|缺题|缺失|缺\s*(?:第|\d|[一二三四五六七八九十])|损坏|破损|不完整|不完全版|不全|模糊|不清晰"
    r"|以下省份适用|必看说明|答题卡|解析卷|解析版|答案卷|答案版|参考答案|[（(]答案[)）]|(?:^|[-_ ])答案$"
)


@dataclass(frozen=True)
class Entry:
    id: str
    root: str
    parts: tuple[str, ...]
    size: int
    mtime: int
    category: Classification

    def public(self):
        return dict(id=self.id, name=self.parts[-1], folder="/".join(self.parts[:-1]),
                    root=self.root, size=self.size, year=self.category.year,
                    subject=self.category.subject, regions=self.category.regions)


def excluded_name(stem):
    # Keep papers explicitly bundled with solutions, skip standalone answer keys.
    standalone_key = ("答案" in stem or "解析" in stem) and not re.search(
        r"(?:及其?|[和与含附+＋])(?:详细)?(?:答案|解析)", stem)
    return EXCLUDED.search(stem) or standalone_key


def scan(desktop):
    entries = {}
    for root in ROOT_NAMES:
        base = desktop / root
        if base.is_symlink() or not base.is_dir():
            continue
        for folder, dirs, files in os.walk(base):
            dirs[:] = sorted(d for d in dirs if not d.startswith("."))
            for name in sorted(files):
                path = Path(folder, name)
                if (name.startswith((".", "~$", "~WRL")) or path.suffix.lower() not in FORMATS
                        or excluded_name(path.stem)):
                    continue
                try:
                    info = path.lstat()
                except FileNotFoundError:
                    continue
                if not stat.S_ISREG(info.st_mode) or not 0 < info.st_size <= MAX_FILE_BYTES:
                    continue
                parts = path.relative_to(base).parts
                key = sha256(os.fsencode(str(path))).hexdigest()
                entries[key] = Entry(key, root, parts, info.st_size, info.st_mtime_ns, classify(root, parts))
    return entries


_lock = Lock()
_updated = float("-inf")
_entries = {}


def catalogue():
    global _updated, _entries
    with _lock:
        if monotonic() - _updated > 120:
            _entries = scan(Path.home() / "Desktop")
            _updated = monotonic()
        return _entries


def search(entries, root="", folder="", query="", offset=0, *, year="", subject="", region=""):
    prefix = tuple(folder.split("/")) if folder else ()
    terms = query.casefold().split()
    folders, matches = set(), []
    years, subjects, regions = set(), set(), set()
    for entry in entries.values():
        if root and entry.root != root or entry.parts[:len(prefix)] != prefix:
            continue
        category = entry.category
        text = " ".join((entry.parts[-1], category.year, category.subject, *category.regions)).casefold()
        if not all(term in text for term in terms):
            continue
        year_matches = not year or year == category.year
        subject_matches = not subject or subject == category.subject
        region_matches = not region or region in category.regions
        if subject_matches and region_matches:
            years.add(category.year)
        if year_matches and region_matches:
            subjects.add(category.subject)
        if year_matches and subject_matches:
            regions.update(category.regions)
        if not (year_matches and subject_matches and region_matches):
            continue
        if root and len(entry.parts) > len(prefix) + 1:
            folders.add(entry.parts[len(prefix)])
        matches.append(entry)
    return dict(roots=list(ROOT_NAMES), folders=sorted(folders), total=len(matches),
                years=sorted(years, key=lambda y: int(y) if y.isdigit() else 0, reverse=True),
                subjects=sorted(subjects), regions=sorted(regions),
                items=[e.public() for e in matches[offset:offset + 30]])


def read_entry(entry, desktop):
    # Open each component relative to the pinned parent directory; never follow links.
    directory = os.O_DIRECTORY | os.O_RDONLY | os.O_NOFOLLOW
    fd = os.open(desktop, os.O_DIRECTORY | os.O_RDONLY)
    try:
        for part in (entry.root, *entry.parts[:-1]):
            child = os.open(part, directory, dir_fd=fd)
            os.close(fd)
            fd = child
        with os.fdopen(os.open(entry.parts[-1], os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK,
                               dir_fd=fd), "rb") as source:
            info = os.fstat(source.fileno())
            if (not stat.S_ISREG(info.st_mode) or info.st_size != entry.size
                    or info.st_mtime_ns != entry.mtime):
                raise OSError("changed")
            data = source.read(entry.size + 1)
            if len(data) != entry.size or os.fstat(source.fileno()).st_mtime_ns != entry.mtime:
                raise OSError("changed")
            return data
    finally:
        os.close(fd)
