"""Attach original OOXML coordinates only where MinerU output proves the match."""

from collections import defaultdict
from io import BytesIO
import posixpath
from zipfile import ZipFile
from lxml import etree as ET
from PIL import Image
from services.reference_layout.native_manifest import source_tree
from ..source_coverage import _paragraph_text
from ..source_docx import _own_images, _pixels


def image_only_word(source):
    root, _ = source_tree(source)
    text = "".join(root.xpath('//*[local-name()="t"]/text()')).strip()
    return len(text) < 12 and bool(root.xpath('//*[local-name()="blip" or local-name()="imagedata"]'))


def bind_word_sources(source, segments, assets, store, template_id, original, prefix):
    _, paragraphs = source_tree(source)
    texts = defaultdict(list)
    images = defaultdict(list)
    original_images = {}
    with ZipFile(BytesIO(source)) as package:
        path = "word/_rels/document.xml.rels"
        relations = {}
        if path in package.namelist():
            rels = ET.fromstring(package.read(path), ET.XMLParser(resolve_entities=False, no_network=True))
            relations = {r.get("Id"): r.get("Target", "") for r in rels if r.get("TargetMode") != "External"}
        for key, node in paragraphs.items():
            text = _paragraph_text(node).strip()
            if text:
                texts[text].append(key)
            for ordinal, (rid, mode) in enumerate(_own_images(node), 1):
                target = posixpath.normpath("word/" + relations.get(rid, ""))
                if not target.startswith("word/media/") or target not in package.namelist():
                    raise ValueError("NATIVE_CAPABILITY_UNTRUSTED_RELATION:TARGET")
                try:
                    data = package.read(target)
                    with Image.open(BytesIO(data)) as source_image:
                        if source_image.width * source_image.height > 40_000_000:
                            raise ValueError("MINERU_IMAGE_INVALID")
                    pixels = _pixels(data)
                except OSError:
                    continue
                anchor = (key, rid, mode, ordinal)
                images[pixels].append(anchor)
                original_images[anchor] = (target, data)
    by_asset = {a["asset_id"]: a for a in assets}
    seen = set()
    for segment in segments:
        if segment["kind"] == "text":
            matches = texts.get(segment["text"], [])
            if len(matches) == 1:
                segment["paragraph_id"] = matches[0]
        elif segment.get("asset_ref") in by_asset and not segment.get("visual_fallback"):
            raw = store.read(by_asset[segment["asset_ref"]]["storage_key"])
            matches = images.get(_pixels(raw), [])
            if len(matches) == 1 and matches[0] not in seen:
                key, rid, mode, ordinal = matches[0]
                segment.update(
                    paragraph_id=key,
                    source_id=f"{prefix}-{key}-i{ordinal}",
                    image_ordinal=ordinal,
                    image_relationship_id=rid,
                    anchor_mode=mode,
                )
                seen.add(matches[0])
    # MinerU may recompress a figure. Preserve the original relationship and
    # exact file independently; never guess which recompressed figure matches.
    for (key, rid, mode, ordinal), (target, data) in original_images.items():
        if (key, rid, mode, ordinal) in seen:
            continue
        name = f"{prefix}-{key}-i{ordinal}"
        with Image.open(BytesIO(data)) as original_image:
            png = BytesIO()
            original_image.convert("RGBA").save(png, "PNG")
        asset = {**store.save(template_id, name + ".png", png.getvalue()), "role": "embedded_image"}
        assets.append(asset)
        segments.append(
            {
                "source_id": name,
                "paragraph_id": key,
                "kind": "image",
                "asset_id": original["asset_id"],
                "asset_ref": asset["asset_id"],
                "page": None,
                "bbox": None,
                "image_relationship_id": rid,
                "anchor_mode": mode,
                "image_ordinal": ordinal,
                "text": "原件内嵌图像；保留图像原件，不补造内容。",
            }
        )
