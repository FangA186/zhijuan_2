"""Exam Template Document Parser.

Supports:
1. Pure Python standard library Docx text extraction (zipfile + xml.etree.ElementTree).
2. Rule-based Fast Template Parser (regex for section titles, question counts, scores).
"""
from __future__ import annotations

import io
import re
import xml.etree.ElementTree as ET
import zipfile
from pathlib import Path
from typing import Any, Literal

from .template_parser_headers import _empty_result, _finalize, _parse_header
from .template_parser_sections import _collect_sections, _score_sections
from .template_parser_answers import ANSWER_HEADER_REGEX as _ANSWER_HEADER_REGEX
from .template_parser_answers import is_answer_boundary as _is_answer_boundary
from .template_parser_images import is_image_file, extract_paragraphs_from_image, extract_paragraphs_from_images
from .template_parser_pdf import PdfTextExtractor

QuestionKind = Literal[
    "single_choice",
    "multiple_choice",
    "true_false",
    "fill_blank",
    "solution",
    "short_answer",
    "essay",
    "material_group",
]


class DocxTextExtractor:
    """Extracts text paragraphs from docx binary streams using standard library."""

    @staticmethod
    def extract_paragraphs(docx_bytes: bytes) -> list[str]:
        if not docx_bytes:
            return []
        try:
            with io.BytesIO(docx_bytes) as bio:
                with zipfile.ZipFile(bio) as zf:
                    if "word/document.xml" not in zf.namelist():
                        return []
                    xml_content = zf.read("word/document.xml")

            tree = ET.fromstring(xml_content)
            ns = {"w": "http://schemas.openxmlformats.org/wordprocessingml/2006/main"}
            paragraphs: list[str] = []

            for p in tree.iterfind(".//w:p", ns):
                text_parts = [node.text for node in p.iterfind(".//w:t", ns) if node.text]
                if text_parts:
                    line = "".join(text_parts).strip()
                    if line:
                        paragraphs.append(line)

            return paragraphs
        except Exception:
            return []


class RuleTemplateParser:
    SECTION_HEADER_REGEX = re.compile(
        r"^\s*(第[一二三四五六七八九十]+(?:大题|部分)*|[一二三四五六七八九十]+|[(（][一二三四五六七八九十]+[)）])[、.．\s]+(.+)"
    )
    ALT_SECTION_HEADER_REGEX = re.compile(
        r"^\s*[【\[]?(单项选择题|多项选择题|单选题|多选题|选择题|填空题|判断题|解答题|综合题|计算题|证明题|书面表达|作文|阅读理解|现代文阅读|文言文阅读|语言表达题|语言表达|语言文字运用|积累与运用)[】\]]?[:：\s]*(.*)"
    )
    ANSWER_HEADER_REGEX = _ANSWER_HEADER_REGEX
    QUESTION_NUM_REGEX = re.compile(r"^\s*(\d{1,3})(?:、|[.．](?!\d))\s*")
    KIND_KEYWORDS = [
        ("multiple_choice", ["多项选择", "多选题", "双项选择"]),
        ("single_choice", ["单项选择", "单选题", "选择题"]),
        ("fill_blank", ["填空题", "填空", "默写", "填词"]),
        ("true_false", ["判断题", "正误判断"]),
        ("essay", ["书面表达", "写作", "作文", "写作题"]),
        ("short_answer", ["简答题", "简答", "问答", "语言表达题", "语言表达"]),
        ("material_group", ["阅读", "综合题", "综合读写", "完形填空", "语言文字运用", "积累与运用", "文言文"]),
        ("solution", ["解答题", "计算题", "证明题", "解答大题", "探究题"]),
    ]

    @classmethod
    def parse(cls, paragraphs: list[str], filename: str = "") -> dict[str, Any]:
        if not paragraphs:
            return _empty_result(filename)
        exam_paragraphs = []
        for index, paragraph in enumerate(paragraphs):
            if cls.is_answer_boundary(paragraph, index):
                break
            exam_paragraphs.append(paragraph)
        if not exam_paragraphs:
            return _empty_result(filename)
        title, duration, total_score = _parse_header(exam_paragraphs, filename)
        raw_sections = _collect_sections(exam_paragraphs, cls)
        parsed, calculated_total, warnings = _score_sections(raw_sections)
        return _finalize(title, duration, total_score, parsed, calculated_total, warnings)

    @classmethod
    def _detect_kind(cls, text: str) -> QuestionKind | None:
        for kind, kws in cls.KIND_KEYWORDS:
            for kw in kws:
                if kw in text:
                    return kind
        return None

    @classmethod
    def is_answer_boundary(cls, paragraph: str, index: int) -> bool:
        return _is_answer_boundary(paragraph, index)


class ExamTemplateService:
    """Extract a reviewable template structure without calling a model."""

    def parse_template(self, filename: str, content_bytes: bytes) -> dict[str, Any]:
        """Extract paragraphs and parse exam structure."""
        if not content_bytes:
            raise ValueError("模板文件为空")

        paragraphs: list[str] = []
        lower_name = filename.lower()

        if is_image_file(lower_name):
            paragraphs = extract_paragraphs_from_image(filename, content_bytes)
        elif lower_name.endswith(".docx"):
            paragraphs = DocxTextExtractor.extract_paragraphs(content_bytes)
        elif lower_name.endswith(".pdf"):
            paragraphs = PdfTextExtractor.extract_paragraphs(content_bytes)
        elif lower_name.endswith((".txt", ".json", ".md")):
            for enc in ("utf-8", "gb18030", "gbk", "latin1"):
                try:
                    text = content_bytes.decode(enc)
                    paragraphs = [line.strip() for line in text.splitlines() if line.strip()]
                    break
                except Exception:
                    continue
        else:
            raise ValueError("当前支持图片(.png/.jpg/.webp)、PDF(.pdf)、Word(.docx)或文本(.txt/.md)模板")

        if not paragraphs:
            raise ValueError("无法读取模板文字，请检查清晰度或文件格式")

        return RuleTemplateParser.parse(paragraphs, filename)

    def parse_multiple_files(self, files: list[tuple[str, bytes]]) -> dict[str, Any]:
        """Extract and parse template structure from multiple files/images in sequence."""
        if not files:
            raise ValueError("未提供任何模板文件或图片")
        if len(files) == 1:
            return self.parse_template(files[0][0], files[0][1])

        all_paragraphs: list[str] = []
        extra_warnings: list[str] = []
        images = [(fn, b) for fn, b in files if is_image_file(fn)]
        docs = [(fn, b) for fn, b in files if not is_image_file(fn)]

        if images:
            img_paras, img_warns = extract_paragraphs_from_images(images)
            all_paragraphs.extend(img_paras)
            extra_warnings.extend(img_warns)

        for fn, b in docs:
            lower = fn.lower()
            if lower.endswith(".docx"):
                all_paragraphs.extend(DocxTextExtractor.extract_paragraphs(b))
            elif lower.endswith(".pdf"):
                all_paragraphs.extend(PdfTextExtractor.extract_paragraphs(b))
            elif lower.endswith((".txt", ".json", ".md")):
                for enc in ("utf-8", "gb18030", "gbk", "latin1"):
                    try:
                        all_paragraphs.extend([line.strip() for line in b.decode(enc).splitlines() if line.strip()])
                        break
                    except Exception:
                        continue

        if not all_paragraphs:
            raise ValueError("未能从上传的文件/图片中提取出文字，请检查清晰度或文件格式")

        result = RuleTemplateParser.parse(all_paragraphs, files[0][0])
        if extra_warnings:
            result.setdefault("warnings", []).extend(extra_warnings)
        return result


template_service = ExamTemplateService()
