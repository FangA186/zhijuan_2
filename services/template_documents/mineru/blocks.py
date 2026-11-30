"""Convert local MinerU blocks into source-bound, private segments."""

import io
import math
from PIL import Image


def content(node):
    value = node.get("content")
    if isinstance(value, str):
        return value.strip()
    if isinstance(value, list):
        return " ".join(filter(None, (content(child) for child in value if isinstance(child, dict))))
    return ""


def image_paths(node):
    if node.get("image_path"):
        yield node["image_path"]
    children = node.get("content")
    if not isinstance(children, list):
        return
    for child in children:
        if isinstance(child, dict):
            yield from image_paths(child)


def normalized_box(block):
    box = block.get("bbox")
    if (
        isinstance(box, list)
        and len(box) == 4
        and all(isinstance(n, (float, int)) and math.isfinite(n) and 0 <= n <= 1 for n in box)
    ):
        x, y, right, bottom = box
        if x < right and y < bottom:
            return [x, y, right - x, bottom - y]
    return None


def store_image(export, path, template_id, store, name):
    image = (export / path).resolve()
    if (
        not image.is_relative_to(export.resolve())
        or not image.is_file()
        or image.stat().st_size > 50 * 1024 * 1024
    ):
        raise ValueError("MINERU_IMAGE_INVALID")
    with Image.open(image) as picture:
        if picture.width * picture.height > 40_000_000:
            raise ValueError("MINERU_IMAGE_INVALID")
        raw = io.BytesIO()
        picture.convert("RGBA").save(raw, format="PNG")
    return {**store.save(template_id, name + ".png", raw.getvalue()), "role": "embedded_image"}


def extract_blocks(page, export, ref, page_no, prefix, store, template_id):
    segments, assets = [], []
    for ordinal, block in enumerate(page["blocks"], 1):
        sid = f"{prefix}-b{ordinal}"
        kind = block["type"]
        base = {
            "source_id": sid,
            "paragraph_id": sid,
            "asset_id": ref["asset_id"],
            "page": page_no,
            "bbox": normalized_box(block),
            "mineru_type": kind,
            "asset_ref": None,
        }
        start = len(segments)
        text = content(block)
        if text:
            segments.append({**base, "kind": "text", "text": text})
        for index, path in enumerate(dict.fromkeys(image_paths(block)), 1):
            image_id = f"{sid}-i{index}"
            asset = store_image(export, path, template_id, store, image_id)
            assets.append(asset)
            segments.append(
                {
                    **base,
                    "source_id": image_id,
                    "kind": "image",
                    "asset_ref": asset["asset_id"],
                    "text": "原件内嵌图像；保留图像原件，不补造内容。",
                    "needs_review": True,
                }
            )
        if len(segments) == start and kind not in {"text", "aside_text", "header", "footer", "page_number"}:
            raise ValueError("MINERU_BLOCK_UNREADABLE")
    return segments, assets
