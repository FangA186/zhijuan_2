"""Deterministic, versioned reference-major layout profile for draft-first rendering.

Records exactly what OOXML reports (paper, orientation, margins, native columns, table
grids, textboxes, fonts); unreadable facts stay ``null`` with an ``unknown_fields`` reason
and are never folded into an A4 single-column default.
"""
from __future__ import annotations

import hashlib
import json
import re
from datetime import datetime, timezone
from io import BytesIO
from zipfile import ZipFile
import xml.etree.ElementTree as ET

from services.reference_layout.extract import DOCX, extract_reference_layout

W = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"
A = "{http://schemas.openxmlformats.org/drawingml/2006/main}"

FONT_ALIASES = {}
# Fonts flagged for substitution on the render host; the actual availability is
# machine-specific, so this list never claims a font is missing, only that it must be
# checked against a fixed substitution version before claiming fidelity.
NEEDS_SUBSTITUTION_HINTS = ("MS Gothic", "MS Mincho", "MS PGothic", "MS PMincho",
                            "Arial Unicode MS", "PMingLiU", "MingLiU")


def _digest(value):
    return hashlib.sha256(json.dumps(value, ensure_ascii=False, sort_keys=True,
        separators=(",", ":")).encode("utf-8")).hexdigest()


def _pt_to_mm(value):
    return round(value / 72.0 * 25.4, 2) if isinstance(value, (int, float)) else None


def _fonts(docx_bytes):
    seen = {}
    theme_faces = set()
    with ZipFile(BytesIO(docx_bytes)) as package:
        payloads = [package.read(name) for name in package.namelist()
                    if name in {"word/document.xml", "word/styles.xml"}
                    or (name.startswith("word/theme/") and name.endswith(".xml"))]
    for payload in payloads:
        root = ET.fromstring(payload)
        for rfonts in root.iter(W + "rFonts"):
            for attr in ("ascii", "hAnsi", "eastAsia", "cs"):
                value = rfonts.get(W + attr)
                if value and value.strip():
                    seen[value.strip()] = seen.get(value.strip(), {attr})
        for tag in (A + "latin", A + "ea"):
            for face in root.iter(tag):
                if face.get("typeface"):
                    theme_faces.add(face.get("typeface"))
    families = set()
    for value in list(seen) + list(theme_faces):
        families.update(token.strip() for token in re.split(r"[;,]", value) if token.strip())
    ordered = sorted(families)
    aliased = {name: FONT_ALIASES[name] for name in ordered if name in FONT_ALIASES}
    needs_substitution = sorted({name for name in ordered if name in NEEDS_SUBSTITUTION_HINTS})
    return {"referenced": ordered, "aliased": aliased, "needs_substitution": needs_substitution}


def _tables(docx_bytes):
    with ZipFile(BytesIO(docx_bytes)) as package:
        root = ET.fromstring(package.read("word/document.xml"))
    result = []
    for index, table in enumerate(root.iter(W + "tbl"), 1):
        grid = table.find(W + "tblGrid")
        defined = [int(col.get(W + "w", 0)) for col in grid.findall(W + "gridCol")] if grid is not None else []
        rows = table.findall(W + "tr")
        row_cells = [len(row.findall(W + "tc")) for row in rows]
        merged = table.find(".//" + W + "gridSpan") is not None or table.find(".//" + W + "vMerge") is not None
        nested = table.find(".//" + W + "tbl") is not None
        result.append({"index": index, "grid_columns": len(defined) if defined else (max(row_cells) if row_cells else 0),
                       "columns_defined": bool(defined), "rows": len(rows),
                       "merged_cells": merged, "nested_table": nested})
    return result


def _textbox_count(docx_bytes):
    with ZipFile(BytesIO(docx_bytes)) as package:
        root = ET.fromstring(package.read("word/document.xml"))
    return len(root.findall(".//" + W + "txbxContent"))


def extract_layout_profile(docx_bytes, source_refs, *, strategy="reference_major_layout_v1",
                           extracted_at=None):
    """Build a DraftLayoutProfile from converted DOCX bytes plus trusted source refs."""
    extracted = extract_reference_layout("reference.docx", DOCX, docx_bytes)
    sections, unknown = [], []
    for index, raw in enumerate(extracted.get("sections") or [], 1):
        size = raw.get("page_size_pt")
        orientation = raw.get("orientation")
        margins = raw.get("margins_pt")
        columns = raw.get("columns")
        if not size or not orientation or margins is None:
            unknown.append({"field": f"sections[{index}].geometry",
                            "reason": "未找到完整页面设置，纸张/方向/页边距保持未知"})
        if columns is None:
            unknown.append({"field": f"sections[{index}].native_columns",
                            "reason": "未见原生分栏定义；双栏可能由表格模拟，见 tables"})
        sections.append({
            "index": index,
            "page_size_pt": size,
            "page_size_mm": {"width": _pt_to_mm((size or {}).get("width")),
                             "height": _pt_to_mm((size or {}).get("height"))} if size else None,
            "orientation": orientation,
            "margins_pt": margins,
            "native_columns": columns,
            "column_spacing_pt": raw.get("column_spacing_pt"),
        })
    fonts = _fonts(docx_bytes)
    tables = _tables(docx_bytes)
    if not tables:
        unknown.append({"field": "tables", "reason": "未检测到表格；原卷若以表格模拟双栏或不含评分表需人工核对"})
    unknown.extend({"field": issue["code"], "reason": issue["detail"]}
                   for issue in extracted.get("reliability", {}).get("issues", [])
                   if issue["code"] != "FONT_SIZE_UNCERTAIN")
    if not sections:
        status = "NOT_DETERMINED"
    elif any("geometry" == item["field"].split(".")[-1] for item in unknown) or \
            any("native_columns" == item["field"].split(".")[-1] for item in unknown):
        status = "PARTIAL"
    else:
        status = "READY"
    profile = {
        "schema_version": 1, "strategy": strategy, "status": status,
        "revision": 1, "source": source_refs,
        "sections": sections, "tables": tables, "textboxes_count": _textbox_count(docx_bytes),
        "fonts": fonts, "unknown_fields": unknown,
        "created_at": extracted_at or datetime.now(timezone.utc).isoformat(),
    }
    profile["layout_hash"] = _digest({k: v for k, v in profile.items() if k != "created_at"})
    return profile


def build_layout_preferences(structure, *, docx_bytes=None, source_refs=None, extracted_at=None,
                             standard_selected=False):
    """Freeze source facts; A4 defaults belong only to a labelled standard preview."""
    structure = structure or {}
    layout = structure.get("layout") or {}
    paper = layout.get("paper_size") if layout.get("paper_size") in {"A3", "A4"} else None
    columns = layout.get("columns") if layout.get("columns") in {1, 2} else None
    if standard_selected:
        return {"source": "standard_draft_v1", "paper_size": paper or "A4",
                "columns": columns or 1, "layout_status": "STANDARD_SELECTED", "reference_notes": []}
    if docx_bytes and structure.get("template_id"):
        profile = extract_layout_profile(docx_bytes, source_refs, extracted_at=extracted_at)
        first = profile["sections"][0] if profile["sections"] else {}
        return {"source": "reference_major_layout_v1", "paper_size": paper,
                "columns": first.get("native_columns"), "layout_status": profile["status"],
                "layout_profile": profile, "reference_notes": []}
    state = (source_refs or {}).get("read_status", "UNKNOWN")
    reasons = {"UNKNOWN": "原卷版式尚未确定；可继续内容编辑和标准预览",
               "UNSUPPORTED": "来源不支持原生 Word 版式；标准定稿需明确选择",
               "READ_FAILED": "原卷读取失败；请恢复来源后重试，未自动选择标准版式"}
    return {"source": "reference_major_layout_v1", "paper_size": paper, "columns": columns,
            "layout_status": state, "reference_notes": [reasons[state]]}


def layout_version(preferences):
    """Versioned layout identifier bound to ``layout_hash``, never a bare strategy string."""
    prefs = preferences or {}
    if prefs.get("binding_hash"):
        return f"{prefs['source']}:{prefs['layout_revision']}:{prefs['binding_revision']}:{prefs['binding_hash']}"
    profile = prefs.get("layout_profile")
    if isinstance(profile, dict) and profile.get("layout_hash"):
        return f"{prefs.get('source', 'reference_major_layout_v1')}:{profile['layout_hash']}"
    return f"{prefs.get('source', 'standard_draft_v1')}:{prefs.get('paper_size', 'A4')}:{prefs.get('columns', 1) or 1}"


def layout_fingerprint(preferences):
    """Compact, audit-ready layout identity frozen on files and confirmations."""
    prefs = preferences or {}
    profile = prefs.get("layout_profile") or {}
    return {"version": layout_version(prefs), "status": prefs.get("layout_status"),
            "layout_hash": profile.get("layout_hash")}