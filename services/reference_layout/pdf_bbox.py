"""Poppler bbox-layout extraction, preserving page and line geometry when available."""
from __future__ import annotations

from html.parser import HTMLParser
import os
from pathlib import Path
import re
import shutil
import subprocess
import tempfile


class _BBox(HTMLParser):
    def __init__(self):
        super().__init__()
        self.pages, self.page, self.line, self.current = [], None, None, None

    def handle_starttag(self, tag, attrs):
        attrs = {key.lower(): value for key, value in attrs}
        if tag == "page":
            self.page = {"width": float(attrs["width"]), "height": float(attrs["height"]), "lines": []}
            self.pages.append(self.page)
        elif tag == "line":
            self.line = {"bbox": [float(attrs[k]) for k in ("xmin", "ymin", "xmax", "ymax")], "text": ""}
        elif tag == "word" and self.line is not None:
            self.current = ""

    def handle_data(self, data):
        if self.current is not None:
            self.current += data

    def handle_endtag(self, tag):
        if tag == "word" and self.current is not None:
            if self.line["text"]:
                self.line["text"] += " "
            self.line["text"] += self.current
            self.current = None
        elif tag == "line" and self.line is not None:
            if self.line["text"]:
                self.page["lines"].append(self.line)
            self.line = None


def extract_pdf_bbox(data: bytes, timeout=45):
    binary = os.getenv("ZHIJUAN_PDFTOTEXT_PATH") or shutil.which("pdftotext")
    if not binary or not Path(binary).is_file():
        return None, {"code": "PDF_BBOX_TOOL_UNAVAILABLE", "detail": "未配置Poppler pdftotext；未生成文本区域坐标。"}
    with tempfile.TemporaryDirectory(prefix="zhijuan-pdf-bbox-") as directory:
        source, output = Path(directory) / "source.pdf", Path(directory) / "layout.html"
        source.write_bytes(data)
        env = {key: os.environ[key] for key in ("PATH", "HOME", "TMPDIR") if key in os.environ}
        try:
            result = subprocess.run([binary, "-bbox-layout", "-enc", "UTF-8", str(source), str(output)],
                cwd=directory, env=env, capture_output=True, timeout=timeout, check=False)
        except (OSError, subprocess.TimeoutExpired):
            return None, {"code": "PDF_BBOX_EXTRACTION_FAILED", "detail": "Poppler版面坐标提取失败或超时。"}
        if result.returncode or not output.is_file() or output.stat().st_size > 12_000_000:
            return None, {"code": "PDF_BBOX_EXTRACTION_FAILED", "detail": "Poppler未生成有效bbox结果。"}
        parser = _BBox()
        parser.feed(output.read_text(encoding="utf-8", errors="replace"))
        return parser.pages, None


def add_pdf_elements(layout, pages):
    for index, source in enumerate(pages, 1):
        target = layout["pages"][index - 1]
        target["page_size_pt"] = {"width": source["width"], "height": source["height"]}
        for number, line in enumerate(source["lines"], 1):
            x0, y0, x1, y1 = line["bbox"]
            label = re.match(r"^\s*([0-9]{1,2}|[一二三四五六七八九十]+)[.、．)）]", line["text"])
            source_id = f"pdf-{index}-line-{number}"
            target["elements"].append({"id": f"pdf-{index}-line-{number}",
                "source_id": source_id, "page": index, "role": "unknown",
                "type": "text", "text": line["text"], "bbox": {"x": x0, "y": y0,
                    "width": x1-x0, "height": y1-y0}, "confidence": 0.95,
                "handwriting_status": "not_applicable", "source_ids": [source_id],
                "question_ref": f"pdf:p{index}:label:{label.group(1)}:occ:{number}" if label else None,
                "number_label_candidate": label.group(1) if label else None,
                "fixed_text": None, "style": {}})
