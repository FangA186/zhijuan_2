"""Real local Vision check over a temporary four-page image-only PDF; no API/model/database."""
from __future__ import annotations

from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path
import time

from PIL import Image, ImageDraw, ImageFont
from pypdf import PdfReader

from services.template_search.pdf_text import extract_pdf_pages
from services.template_search.structure import parse_structure
from services.template_search.storage import validate_files

ROOT = Path(__file__).resolve().parents[3]
OUTPUT = Path(__file__).with_name("pdf-scan-ocr-native.json")
FONT = next((Path(value) for value in ("/System/Library/Fonts/Supplemental/Songti.ttc",
    "/System/Library/Fonts/STHeiti Medium.ttc") if Path(value).is_file()), None)
PAGES = [
    ["上海春考数学", "一、选择题（共1小题，每题2分）", "1. 请计算2+3的结果。", "north"],
    ["二、填空题（共1小题，每题2分）", "2. 请计算3+4的和。", "east"],
    ["三、解答题（共1小题，每题4分）", "3. 解方程：x+1=3。", "south"],
    ["四、选择题（共1小题，每题2分）", "4. 请计算5-2的结果。", "west"],
]


def scanned_pdf() -> bytes:
    if FONT is None:
        raise RuntimeError("Synthetic scan needs a readable local Chinese font")
    images = []
    for page_number, lines in enumerate(PAGES, 1):
        image = Image.new("RGB", (1240, 1754), "white")
        draw = ImageDraw.Draw(image)
        font = ImageFont.truetype(str(FONT), 48)
        draw.text((90, 100), f"第{page_number}页/共4页", font=font, fill="black")
        for index, line in enumerate(lines):
            draw.text((90, 260 + index * 150), line, font=font, fill="black")
        images.append(image)
    output = BytesIO()
    images[0].save(output, format="PDF", save_all=True, append_images=images[1:], resolution=150)
    return output.getvalue()


def main() -> None:
    data = scanned_pdf()
    reader = PdfReader(BytesIO(data))
    if len(reader.pages) != 4 or any((page.extract_text() or "").strip() for page in reader.pages):
        raise AssertionError("fixture must be a four-page image-only PDF")
    started = time.monotonic()
    result = extract_pdf_pages(data)
    parsed = parse_structure(validate_files([("synthetic-scan.pdf", data)]))
    page_reports = []
    for index, text in enumerate(result["page_texts"]):
        page_reports.append({"page": index + 1, "recognized": bool(text.strip()),
            "has_chinese": any("\u4e00" <= char <= "\u9fff" for char in text),
            "recognized_characters": len(text), "text_sha256": sha256(text.encode()).hexdigest()})
    record = {"executor": "GPT-6-Luna-Max", "fixture": "temporary four-page image-only Chinese math PDF",
        "real_ocr": True, "model_calls": False, "network_requests": False, "database_writes": False,
        "page_count": result["page_count"], "ocr_pages": result["ocr_pages"],
        "source_complete": result["source_complete"], "missing_pages": result["missing_pages"],
        "errors": result["errors"], "elapsed_seconds": round(time.monotonic() - started, 3),
        "pages": page_reports, "template_parse_complete": parsed["complete"],
        "review_codes": [item["code"] for item in parsed["review_items"]],
        "source_sha256": sha256(Path(__file__).read_bytes()).hexdigest()}
    OUTPUT.write_text(json.dumps(record, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    if not result["source_complete"] or result["missing_pages"] or len(page_reports) != 4 or \
            any(not item["recognized"] for item in page_reports):
        raise SystemExit("Native scan OCR did not read every page; see pdf-scan-ocr-native.json")
    print(json.dumps({key: value for key, value in record.items() if key not in {"pages", "errors"}}, ensure_ascii=False))


if __name__ == "__main__":
    main()
