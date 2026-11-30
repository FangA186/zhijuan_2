"""PDF text extractor using pypdf for exam template parsing."""
from __future__ import annotations

import io
from pathlib import Path
from typing import Any
import pypdf


class PdfTextExtractor:
    """Extracts text paragraphs from PDF binary streams using pypdf."""

    @staticmethod
    def extract_paragraphs(pdf_bytes: bytes) -> list[str]:
        if not pdf_bytes:
            return []
        try:
            reader = pypdf.PdfReader(io.BytesIO(pdf_bytes))
            paragraphs: list[str] = []
            for page in reader.pages:
                text = page.extract_text() or ""
                for line in text.splitlines():
                    cleaned = line.strip()
                    if cleaned:
                        paragraphs.append(cleaned)
            return paragraphs
        except Exception:
            return []
