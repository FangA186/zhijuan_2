"""Private local storage for original teacher uploads and fetched source files."""
from __future__ import annotations

import hashlib
import io
import os
import re
import tempfile
import uuid
import zipfile
from pathlib import Path
from typing import Any

STORE_DIR = Path(os.getenv("ZHIJUAN_TEMPLATE_STORE_DIR", "uploads/templates")).resolve()
from services.upload_limits import MAX_FILE_BYTES, MAX_TOTAL_BYTES
MAX_FILES = 10
MEDIA_PDF = "application/pdf"
MEDIA_DOCX = "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
MEDIA_DOC = "application/msword"
MEDIA_RTF = "application/rtf"
LEGACY_MEDIA = frozenset({MEDIA_DOC, MEDIA_RTF})
_MIME_BY_EXT = {
    ".pdf": MEDIA_PDF, ".docx": MEDIA_DOCX, ".doc": MEDIA_DOC, ".rtf": MEDIA_RTF,
    ".png": "image/png", ".jpg": "image/jpeg", ".jpeg": "image/jpeg", ".webp": "image/webp",
}
_OLE2_MAGIC = b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1"
_WORD_STREAM = b"W\x00o\x00r\x00d\x00D\x00o\x00c\x00u\x00m\x00e\x00n\x00t"


def _safe_filename(value: str) -> str:
    name = Path(value.replace("\\", "/")).name
    name = re.sub(r"[^\w .()\-\u3400-\u9fff]", "_", name).strip(" .")
    if not name or len(name) > 180:
        raise ValueError("文件名无效")
    return name


def _sniff_media(data: bytes) -> str | None:
    """Trust file content, not the extension: teachers rename files constantly."""
    if data.startswith(b"%PDF-"):
        return MEDIA_PDF
    if data.startswith(b"PK\x03\x04"):
        return MEDIA_DOCX
    if data.startswith(_OLE2_MAGIC):
        return MEDIA_DOC
    if data[:5].lower() == b"{\\rtf":
        return MEDIA_RTF
    if data.startswith(b"\x89PNG\r\n\x1a\n"):
        return "image/png"
    if data.startswith(b"\xff\xd8\xff"):
        return "image/jpeg"
    if len(data) >= 12 and data[:4] == b"RIFF" and data[8:12] == b"WEBP":
        return "image/webp"
    return None


def _media_type(filename: str, data: bytes) -> str:
    ext = Path(filename).suffix.lower()
    expected = _MIME_BY_EXT.get(ext)
    if not expected:
        raise ValueError("只支持 PDF、DOCX、DOC、RTF、PNG、JPG 和 WEBP")
    media = _sniff_media(data)
    if media is None:
        raise ValueError("无法识别的文件格式：内容既不是 PDF/Word 文档，也不是受支持的图片")
    if media == MEDIA_DOCX and not _valid_docx(data):
        raise ValueError("DOCX 文件已损坏或缺少正文，请用 Word 打开后另存为 .docx")
    if media == MEDIA_DOC and _WORD_STREAM not in data:
        raise ValueError("这个 .doc 实际不是 Word 文档（可能是表格、幻灯片或已损坏），请另存为 .docx")
    word_pair = (media in {MEDIA_DOC, MEDIA_DOCX, MEDIA_RTF}
                 and expected in {MEDIA_DOC, MEDIA_DOCX, MEDIA_RTF})
    if media != expected and not word_pair:
        raise ValueError("文件扩展名与实际内容不匹配")
    return media


def _valid_docx(data: bytes) -> bool:
    try:
        with zipfile.ZipFile(io.BytesIO(data)) as archive:
            if "word/document.xml" not in archive.namelist():
                return False
            return sum(info.file_size for info in archive.infolist()) <= 80 * 1024 * 1024
    except (OSError, zipfile.BadZipFile, RuntimeError):
        return False


def _convert_legacy(filename: str, data: bytes, media: str) -> tuple[str, bytes]:
    """Convert Word 97-2003 / RTF to DOCX so one pipeline serves every teacher file."""
    from services.template_documents.source_conversion import legacy_to_docx
    extension = ".rtf" if media == MEDIA_RTF else ".doc"
    try:
        converted = legacy_to_docx(
            data, extension=extension if extension in {".doc", ".rtf"} else ".doc")
    except ValueError as exc:
        raise ValueError(f"{filename}：{exc}") from exc
    except (RuntimeError, OSError) as exc:
        raise ValueError(
            f"{filename}：{exc}；请在 Word/WPS 中另存为 .docx 后重新上传") from exc
    return Path(filename).stem + ".docx", converted


def validate_files(files: list[tuple[str, bytes]]) -> list[dict[str, Any]]:
    if not files or len(files) > MAX_FILES:
        raise ValueError("每次上传 1 到 10 个文件")
    total = 0
    result = []
    image = []
    for filename, data in files:
        filename = _safe_filename(filename)
        if not data or len(data) > MAX_FILE_BYTES:
            raise ValueError("单个文件不能为空且不得超过 50 MB")
        media = _media_type(filename, data)
        converted_from = None
        if media in LEGACY_MEDIA:
            converted_from = media
            filename, data = _convert_legacy(filename, data, media)
            media = MEDIA_DOCX
        total += len(data)
        image.append(media.startswith("image/"))
        item = {"filename": filename, "bytes": data, "media_type": media}
        if converted_from:
            item["converted_from"] = converted_from
        result.append(item)
    if total > MAX_TOTAL_BYTES:
        raise ValueError("单次上传总大小不得超过 50 MB")
    if any(image) and not all(image):
        raise ValueError("请上传单个 PDF/DOCX，或按顺序上传多张图片")
    if not any(image) and len(files) > 1:
        raise ValueError("PDF/DOCX 仅支持单文件上传，多页图片请按顺序上传")
    return result


class TemplateFileStore:
    def __init__(self, root: Path | str | None = None):
        self.root = Path(root or STORE_DIR).resolve()

    def save(self, template_id: str, filename: str, data: bytes, media_type: str | None = None,
             asset_id: str | None = None, replace_existing: bool = False) -> dict[str, Any]:
        filename = _safe_filename(filename)
        if not data or len(data) > MAX_FILE_BYTES:
            raise ValueError("单个文件不能为空且不得超过 50 MB")
        media = _media_type(filename, data)
        if media_type and media_type != media:
            raise ValueError("文件 MIME 类型不匹配")
        stable_id = asset_id is not None
        asset_id = str(uuid.uuid4()) if not stable_id else str(uuid.UUID(asset_id))
        ext = Path(filename).suffix.lower()
        key = f"{template_id}/{asset_id}{ext}"
        path = self.root / key
        self.root.mkdir(mode=0o700, parents=True, exist_ok=True)
        os.chmod(self.root, 0o700)
        path.parent.mkdir(mode=0o700, exist_ok=True)
        os.chmod(path.parent, 0o700)
        try:
            fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        except FileExistsError:
            if not stable_id or path.is_symlink():
                raise
            previous = self.read(key)
            if previous != data:
                if not replace_existing: raise
                fd, temporary = tempfile.mkstemp(prefix=".generated-", dir=path.parent)
                try:
                    os.fchmod(fd, 0o600)
                    with os.fdopen(fd, "wb") as target:
                        target.write(data)
                    os.replace(temporary, path)
                except Exception:
                    try: os.unlink(temporary)
                    except OSError: pass
                    raise
        else:
            with os.fdopen(fd, "wb") as target:
                target.write(data)
        return {"asset_id": asset_id, "storage_key": key, "filename": filename,
                "media_type": media, "size": len(data), "sha256": hashlib.sha256(data).hexdigest()}

    def read(self, storage_key: str) -> bytes:
        original = self.root / storage_key
        if original.is_symlink():
            raise FileNotFoundError("模板原件不存在")
        path = original.resolve()
        if self.root not in path.parents or not path.is_file():
            raise FileNotFoundError("模板原件不存在")
        return path.read_bytes()

    def remove_template(self, template_id: str) -> None:
        directory = self.root / template_id
        if directory.is_symlink():
            return
        resolved = directory.resolve()
        if self.root not in resolved.parents or not resolved.is_dir():
            return
        for child in resolved.iterdir():
            if child.is_file() and not child.is_symlink():
                child.unlink()
        resolved.rmdir()
