"""Vision-based local photo candidates; never certifies handwriting or page identity."""
from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

from PIL import Image, ImageChops, ImageOps
from .image_geometry import gap_split, line_candidates
from .image_orientation import (choose as choose_orientation, exif_matrix, horizontal_spread,
                                rotation_matrix, matrix_product, score as orientation_score)
from .ocr_rows import merge_ocr_rows
from .question_labels import label_candidate

ROOT = Path(__file__).resolve().parents[2]
SOURCE = ROOT / "tools/mac_vision_layout.swift"
CACHE = ROOT / ".runtime/native-layout" / ("mac-vision-layout-" + hashlib.sha256(SOURCE.read_bytes()).hexdigest()[:16])


def _binary(timeout=120):
    if sys.platform != "darwin":
        raise RuntimeError("照片版式候选需要macOS Vision")
    if not CACHE.is_file():
        compiler = shutil.which("xcrun")
        if not compiler:
            raise RuntimeError("macOS本地布局OCR需要Apple命令行工具")
        CACHE.parent.mkdir(parents=True, exist_ok=True)
        try:
            subprocess.run([compiler, "swiftc", str(SOURCE), "-O", "-o", str(CACHE)],
                           check=True, capture_output=True, timeout=min(120, timeout))
        except (OSError, subprocess.SubprocessError) as exc:
            raise RuntimeError("macOS Vision布局工具编译失败或超时") from exc
    return CACHE


def _run(data, timeout, single_orientation=False, choice_labels=False):
    with tempfile.TemporaryDirectory(prefix="zhijuan-layout-") as directory:
        source = Path(directory) / "source.jpg"
        source.write_bytes(data)
        try:
            command = [str(_binary(timeout))]
            if single_orientation:
                command.append("--letters" if choice_labels else "--single")
            command.append(str(source))
            result = subprocess.run(command, capture_output=True,
                                    check=True, timeout=timeout)
        except (OSError, subprocess.SubprocessError) as exc:
            raise RuntimeError("macOS Vision版式提取失败或超时") from exc
        return json.loads(result.stdout)


def _suppress_colored_ink(image):
    red, green, blue = image.convert("RGB").split()
    brightest = ImageChops.lighter(ImageChops.lighter(red, green), blue)
    darkest = ImageChops.darker(ImageChops.darker(red, green), blue)
    neutral = ImageChops.difference(brightest, darkest).point(lambda value: 255 if value < 42 else 0)
    gray = ImageOps.grayscale(image)
    white = Image.new("L", image.size, 255)
    filtered = Image.composite(gray, white, neutral)
    output = __import__("io").BytesIO()
    filtered.save(output, format="PNG")
    return output.getvalue()


def _coreimage_rectify(image, corners, timeout):
    with tempfile.TemporaryDirectory(prefix="zhijuan-perspective-") as directory:
        source, output = Path(directory)/"oriented.png", Path(directory)/"corrected.png"
        image.save(source, format="PNG")
        arguments = [str(_binary(timeout)), "--rectify", str(source), str(output)]
        arguments.extend(str(value) for point in corners for value in point)
        try:
            subprocess.run(arguments, capture_output=True, check=True, timeout=timeout)
            return Image.open(output).convert("RGB")
        except (OSError, subprocess.SubprocessError, ValueError):
            return None


def extract_image_candidates(data, asset_id, deadline_seconds=120):
    """Return full photo pages and optional column/page-boundary candidates."""
    raw = _run(data, deadline_seconds)
    with Image.open(__import__("io").BytesIO(data)) as original:
        raw_size = original.size
    selected, selection_method = choose_orientation(raw["orientations"], raw_size)
    with Image.open(__import__("io").BytesIO(data)) as opened:
        raw_width, raw_height = opened.size
        exif_orientation = int(opened.getexif().get(274, 1))
        image = ImageOps.exif_transpose(opened).convert("RGB")
    rotation = int(selected["rotation"])
    exif_transform, original_width, original_height = exif_matrix(exif_orientation, raw_width, raw_height)
    rotation_transform = rotation_matrix(rotation, original_width, original_height)
    source_to_upright = matrix_product(rotation_transform, exif_transform)
    image = image.rotate(-rotation, expand=True) if rotation else image
    width, height = image.size
    clean = _run(_suppress_colored_ink(image), deadline_seconds, single_orientation=True)
    rows = merge_ocr_rows(clean["orientations"][0]["text"], selected["text"], width, height)
    transform = {"kind": "right_angle_rotation", "exif_orientation": exif_orientation,
        "rotation_degrees": rotation, "source_to_upright_matrix": source_to_upright}
    elements = line_candidates(image)
    parent_label = None
    question_labels = []
    for row_number, row in enumerate(rows, 1):
        bx, by, bw, bh = row["bbox"]
        box_px = {"x": bx*width, "y": (1-by-bh)*height,
                  "width": bw*width, "height": bh*height}
        label = label_candidate(row["text"], parent_label)
        parent_label = label["next_parent"]
        question_ref = (f"src:{asset_id}:p1:{label['question_ref']}"
                        if label["question_ref"] else None)
        if label["printed_label"]:
            question_labels.append(label["printed_label"])
        elements.append({"id": f"image-1-text-{row_number}",
            "source_id": f"{asset_id}:ocr:{row_number}", "page": 1, "role": "unknown",
            "type": "text", "text": row["text"], "bbox": None, "bbox_px": box_px,
            "bbox_normalized": {"x": bx, "y": 1-by-bh, "width": bw, "height": bh},
            "font_size_px": bh*height, "font_size_pt": None,
            "printed_text_candidate": True, "confidence": float(row["confidence"]),
            "handwriting_status": "unknown", "number_label_candidate": label["printed_label"],
            "parent_label_candidate": label["parent_label"], "question_ref": question_ref,
            "ocr_row_source": row.get("row_source"), "source_ids": [asset_id],
            "fixed_text": None, "style": {}, "editable": False})
    columns, region_candidates = [], []
    for index, region in enumerate(gap_split(rows, width, height), 1):
        x0, y0, x1, y1 = region["bbox"]
        candidate = {"id": f"{asset_id}:{region['role']}-candidate-{index}", "role": region["role"],
            "bbox_px": {"x": x0, "y": y0, "width": x1-x0, "height": y1-y0},
            "bbox_normalized": {"x": x0/width, "y": y0/height,
                "width": (x1-x0)/width, "height": (y1-y0)/height},
            "confidence": region["confidence"], "source_ids": [asset_id],
            "transform": transform}
        (columns if region["role"] == "column" else region_candidates).append(candidate)
    page = {"image": image, "source_bbox_px": [0, 0, width, height],
        "transform": transform, "confidence": 0.6, "elements": elements,
        "paper_size_candidates": ([{"name": "A4", "confidence": 0.55}]
            if abs(min(width, height)/max(width, height)-0.707) < 0.08 else []),
        "column_candidates": columns, "region_candidates": region_candidates,
        "question_label_candidates": sorted(set(question_labels))}
    page_regions = []
    for index, rectangle in enumerate(selected["rectangles"], 1):
        corners = [[float(x)*width, (1-float(y))*height] for x, y in rectangle["corners"]]
        box = [min(p[0] for p in corners), min(p[1] for p in corners),
               max(p[0] for p in corners), max(p[1] for p in corners)]
        rectified = _coreimage_rectify(image, rectangle["corners"], deadline_seconds)
        page_regions.append({"id": f"{asset_id}:page-boundary-{index}", "role": "page_boundary",
            "bbox_px": {"x": box[0], "y": box[1], "width": box[2]-box[0], "height": box[3]-box[1]},
            "corners_normalized": rectangle["corners"], "confidence": float(rectangle["confidence"]),
            "image": rectified, "rectified_with": "CoreImage" if rectified else None,
            "transform": {**transform, "perspective_source_corners_normalized": rectangle["corners"]}})
    issues = [
            {"code": "HANDWRITING_NOT_CLASSIFIED", "detail": "Vision文本可能包含批注；不标为固定印刷文字。"},
            {"code": "COLUMN_LAYOUT_UNCONFIRMED", "detail": "物理分页与双栏版式尚未由教师确认。"}]
    if selection_method == "ambiguous_preserve_source":
        issues.append({"code": "ORIENTATION_AMBIGUOUS", "detail": "方向评分接近；保留原方向并列出其他方向供确认。"})
    if not selected["rectangles"]:
        issues.append({"code": "PERSPECTIVE_RECTANGLE_NOT_DETECTED",
                       "detail": "Vision没有高置信页面四边形，未执行透视矫正。"})
    elif any(region["image"] is None for region in page_regions):
        issues.append({"code": "COREIMAGE_RECTIFICATION_FAILED",
                       "detail": "检测到边界但透视变换失败；保留完整原图及四边形坐标。"})
    if columns:
        issues.append({"code": "COLUMN_LAYOUT_UNCONFIRMED",
                       "detail": "依据贯穿文字列之间的竖向空带提出栏候选；不自动确认栏数。"})
    issues.append({"code": "COLOR_FILTER_NOT_HANDWRITING_PROOF",
                   "detail": "临时弱化红蓝高饱和笔迹；黑色手写仍无法可靠区分。"})
    return {"rotation": rotation, "orientation_score": orientation_score(selected),
        "orientation_scores": [{"rotation": int(row["rotation"]), "score": orientation_score(row),
                                 "horizontal_spread_gap": horizontal_spread(row)}
                                for row in raw["orientations"]],
        "orientation_selection": selection_method, "source_size_px": [width, height],
        "source_photo_size_px": [width, height], "pages": [page],
        "column_candidates": columns, "page_boundary_candidates": page_regions,
        "ocr_rows": rows, "issues": issues}
