"""Local black-and-white pedagogical illustration generator using Pillow."""
from __future__ import annotations

import hashlib
import io
from typing import Tuple
from PIL import Image, ImageDraw

_ALLOWED_SCENES = {
    "campus": "黑白简笔画：校园操场与教学楼前，两名戴红领巾的小学生正在活动。",
    "family": "黑白简笔画：家庭书房内，书桌上放有台灯和课本，学生正在书桌旁阅读。",
    "community": "黑白简笔画：居民社区道路旁，设有分类垃圾箱和长椅，居民正在公共区域行走。",
    "public": "黑白简笔画：城市公共场所的公交车站台前，设有候车亭与斑马线，行人正在有序候车。",
}


def draw_scene(scene_key: str, width: int = 400, height: int = 260) -> Tuple[bytes, str, str]:
    """Draw a constrained black-and-white scene illustration.

    Returns:
        (png_bytes, sha256_hash, neutral_alt_description)
    """
    key = scene_key.strip().lower()
    if key not in _ALLOWED_SCENES:
        key = "campus"
    alt_text = _ALLOWED_SCENES[key]

    img = Image.new("RGB", (width, height), color="white")
    draw = ImageDraw.Draw(img)

    # Outer border
    draw.rectangle([(2, 2), (width - 3, height - 3)], outline="black", width=2)
    # Ground line
    ground_y = int(height * 0.78)
    draw.line([(10, ground_y), (width - 10, ground_y)], fill="black", width=2)

    if key == "campus":
        _draw_campus(draw, width, height, ground_y)
    elif key == "family":
        _draw_family(draw, width, height, ground_y)
    elif key == "community":
        _draw_community(draw, width, height, ground_y)
    else:
        _draw_public(draw, width, height, ground_y)

    buf = io.BytesIO()
    img.save(buf, format="PNG")
    png_bytes = buf.getvalue()
    sha256 = hashlib.sha256(png_bytes).hexdigest()
    return png_bytes, sha256, alt_text


def _draw_campus(draw: ImageDraw.ImageDraw, w: int, h: int, ground_y: int):
    # School building outline
    draw.rectangle([(30, 60), (190, ground_y)], outline="black", width=2)
    # Roof triangle
    draw.polygon([(25, 60), (110, 25), (195, 60)], outline="black", fill="white")
    # Windows
    for row in range(3):
        for col in range(3):
            wx = 45 + col * 45
            wy = 80 + row * 38
            draw.rectangle([(wx, wy), (wx + 25, wy + 22)], outline="black", width=1)
            draw.line([(wx + 12, wy), (wx + 12, wy + 22)], fill="black", width=1)
    # Flagpole
    draw.line([(230, 40), (230, ground_y)], fill="black", width=2)
    draw.polygon([(230, 40), (265, 52), (230, 65)], outline="black", fill="white")
    # Students (stick-figure style)
    _draw_stick_figure(draw, 290, ground_y, 48)
    _draw_stick_figure(draw, 340, ground_y, 48)


def _draw_family(draw: ImageDraw.ImageDraw, w: int, h: int, ground_y: int):
    # Desk
    draw.rectangle([(80, ground_y - 50), (260, ground_y)], outline="black", width=2)
    # Desk lamp
    draw.line([(100, ground_y - 50), (100, ground_y - 95)], fill="black", width=2)
    draw.arc([(85, ground_y - 115), (115, ground_y - 85)], 180, 360, fill="black", width=2)
    # Books on desk
    draw.rectangle([(130, ground_y - 65), (175, ground_y - 50)], outline="black", width=1)
    # Bookshelf
    draw.rectangle([(290, 40), (370, ground_y)], outline="black", width=2)
    for shelf_y in (95, 145):
        draw.line([(290, shelf_y), (370, shelf_y)], fill="black", width=2)
    # Student sitting near desk
    _draw_stick_figure(draw, 210, ground_y, 52)


def _draw_community(draw: ImageDraw.ImageDraw, w: int, h: int, ground_y: int):
    # Tree
    draw.rectangle([(55, ground_y - 70), (70, ground_y)], outline="black", width=2)
    draw.ellipse([(20, ground_y - 140), (105, ground_y - 65)], outline="black", fill="white", width=2)
    # Recycling bins
    for idx, label in enumerate(("厨余", "可回收", "其他")):
        bx = 130 + idx * 45
        draw.rectangle([(bx, ground_y - 50), (bx + 35, ground_y)], outline="black", width=2)
        draw.rectangle([(bx + 4, ground_y - 42), (bx + 31, ground_y - 15)], outline="black", width=1)
    # Bench
    draw.line([(290, ground_y - 25), (360, ground_y - 25)], fill="black", width=3)
    draw.line([(300, ground_y - 25), (300, ground_y)], fill="black", width=2)
    draw.line([(350, ground_y - 25), (350, ground_y)], fill="black", width=2)
    # Pedestrian
    _draw_stick_figure(draw, 270, ground_y, 50)


def _draw_public(draw: ImageDraw.ImageDraw, w: int, h: int, ground_y: int):
    # Bus stop shelter
    draw.line([(50, 60), (180, 60)], fill="black", width=3)
    draw.line([(70, 60), (70, ground_y)], fill="black", width=2)
    draw.line([(160, 60), (160, ground_y)], fill="black", width=2)
    draw.rectangle([(190, ground_y - 90), (220, ground_y - 30)], outline="black", width=2)
    draw.line([(205, ground_y - 30), (205, ground_y)], fill="black", width=2)
    # Zebra crossing stripes
    for stripe_x in range(250, 370, 25):
        draw.rectangle([(stripe_x, ground_y - 10), (stripe_x + 15, ground_y)], outline="black", fill="white", width=1)
    # Pedestrian
    _draw_stick_figure(draw, 115, ground_y, 48)
    _draw_stick_figure(draw, 290, ground_y, 50)


def _draw_stick_figure(draw: ImageDraw.ImageDraw, cx: int, gy: int, height: int):
    head_r = int(height * 0.16)
    head_cy = gy - height + head_r
    draw.ellipse([(cx - head_r, head_cy - head_r), (cx + head_r, head_cy + head_r)], outline="black", fill="white", width=2)
    body_top = head_cy + head_r
    body_bot = gy - int(height * 0.42)
    draw.line([(cx, body_top), (cx, body_bot)], fill="black", width=2)
    # Arms
    arm_y = body_top + int((body_bot - body_top) * 0.35)
    draw.line([(cx - int(height * 0.22), arm_y + 8), (cx, arm_y), (cx + int(height * 0.22), arm_y + 8)], fill="black", width=2)
    # Legs
    draw.line([(cx, body_bot), (cx - int(height * 0.18), gy)], fill="black", width=2)
    draw.line([(cx, body_bot), (cx + int(height * 0.18), gy)], fill="black", width=2)
