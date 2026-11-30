"""Image text extraction for exam template parsing via local OCR."""
from __future__ import annotations

import tempfile
from pathlib import Path
from typing import Any
from tools.vocab_ocr import run_ocr

IMAGE_EXTENSIONS = {".png", ".jpg", ".jpeg", ".webp", ".bmp"}


def is_image_file(filename: str) -> bool:
    """Check if the given filename is a supported image format."""
    return Path(filename).suffix.lower() in IMAGE_EXTENSIONS


def extract_paragraphs_from_image(filename: str, content_bytes: bytes, *, timeout_seconds: float = 45,
                                  compile_timeout_seconds: float = 90) -> list[str]:
    """Run local OCR on an image byte stream and return extracted text lines."""
    if not content_bytes:
        return []
    ext = Path(filename).suffix.lower()
    if ext not in IMAGE_EXTENSIONS:
        ext = ".jpg"
    with tempfile.NamedTemporaryFile(suffix=ext, delete=False) as tmp:
        tmp.write(content_bytes)
        tmp_path = tmp.name

    try:
        raw_text = run_ocr(tmp_path, timeout_seconds=timeout_seconds,
                           compile_timeout_seconds=compile_timeout_seconds)
        paragraphs = [line.strip() for line in raw_text.splitlines() if line.strip()]
        return paragraphs
    finally:
        try:
            Path(tmp_path).unlink(missing_ok=True)
        except Exception:
            pass


def extract_paragraphs_from_images(
    images: list[tuple[str, bytes]],
) -> tuple[list[str], list[str]]:
    """Extract paragraphs across multiple ordered images and collect warnings."""
    all_paragraphs: list[str] = []
    warnings: list[str] = []

    for index, (fname, raw_bytes) in enumerate(images, start=1):
        lines = extract_paragraphs_from_image(fname, raw_bytes)
        if not lines:
            warnings.append(f"第 {index} 张图片（{fname}）未能识别出文字，请确认图片清晰度")
        else:
            all_paragraphs.extend(lines)

    return all_paragraphs, warnings
