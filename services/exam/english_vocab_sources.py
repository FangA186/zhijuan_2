"""Resolve only registered or locally uploaded vocabulary images."""
from pathlib import Path
from typing import Any

from services.api.routes.vocab_image_routes import CUSTOM_VOCAB_DIR, _detect_image_type

_IMAGE_EXTENSIONS = {".jpg", ".jpeg", ".png", ".webp"}
_PAGE_KEYS = {"filename", "page_num", "order", "rel_path", "url", "original_filename", "size_bytes", "mime_type"}
_MAX_PAGES = 15
_MAX_IMAGE_BYTES = 15 * 1024 * 1024


def catalog_context(spec: dict[str, Any]):
    material_id = spec.get("material_id")
    if not isinstance(material_id, str) or not material_id:
        raise ValueError("英语命题需要先选择有已登记词表的教材")
    from services.curriculum import curriculum_service
    repo = curriculum_service.repo
    repo.ensure_loaded()
    record = repo._vocab_by_material_id.get(material_id)
    if not isinstance(record, dict) or not isinstance(record.get("images"), list) or not record["images"]:
        raise ValueError("当前英语教材没有已登记的词表图片")
    from services.curriculum.search_context import validate_search_context
    context = validate_search_context({"textbook_id": material_id, "subject": spec.get("subject_label"),
        "grade": spec.get("grade_label"), "volume": spec.get("module")})
    if context["subject"] not in {"英语", "English"} or context["stage_code"] != spec.get("stage"):
        raise ValueError("词表教材与当前英语学科或学段不一致")
    return repo, record, context


def selected_pages(record: dict[str, Any], config: dict[str, Any]):
    default = record["images"]
    customized = config.get("is_vocab_customized", False)
    selected = config.get("active_vocab_images")
    if type(customized) is not bool or (selected is not None and not isinstance(selected, list)):
        raise ValueError("英语词表图片选择格式无效")
    if not customized:
        if selected is not None and [x.get("filename") for x in selected if isinstance(x, dict)] != [
                x.get("filename") for x in default if isinstance(x, dict)]:
            raise ValueError("默认词表图片选择与当前教材目录不一致")
        selected = default
    if not isinstance(selected, list) or not selected or len(selected) > _MAX_PAGES:
        raise ValueError("英语命题需选择1至15页已登记词表或本地上传图片")
    official = {x["filename"]: x for x in default if isinstance(x, dict) and isinstance(x.get("filename"), str)}
    result, names, orders = [], set(), set()
    for request in selected:
        if not isinstance(request, dict) or set(request) - _PAGE_KEYS:
            raise ValueError("英语词表图片字段无效")
        name = request.get("filename")
        if not isinstance(name, str) or not name or name in names:
            raise ValueError("英语词表图片缺少文件名或存在重复选择")
        names.add(name)
        image = official.get(name)
        if image:
            if any(key in request and request[key] != image.get(key) for key in _PAGE_KEYS - {"original_filename", "size_bytes", "mime_type"}):
                raise ValueError("词表图片信息与当前教材目录不一致")
            page = dict(image)
            source = "textbook_catalog"
        else:
            if (not name.startswith("custom_") or Path(name).name != name or ".." in name
                    or Path(name).suffix.lower() not in _IMAGE_EXTENSIONS):
                raise ValueError("英语词表图片必须属于当前教材目录或本地上传资产")
            url, rel = f"/v1/curriculum/vocab/custom-images/{name}", f"custom/{name}"
            if request.get("url") not in {None, url} or request.get("rel_path") not in {None, rel}:
                raise ValueError("词表图片不能引用外部URL或其他本地路径")
            page_num, order = request.get("page_num"), request.get("order")
            if any(type(v) is not int or not 1 <= v <= 1000 for v in (page_num, order)):
                raise ValueError("自定义词表页码或顺序无效")
            page, source = {"filename": name, "page_num": page_num, "order": order}, "teacher_uploaded"
        page_num, order = page.get("page_num"), page.get("order")
        if any(type(v) is not int or not 1 <= v <= 1000 for v in (page_num, order)) or order in orders:
            raise ValueError("英语词表页码或顺序无效")
        orders.add(order)
        result.append((page, source))
    return sorted(result, key=lambda pair: (pair[0]["order"], pair[0]["page_num"], pair[0]["filename"]))


def read_page(repo, material_id: str, image: dict[str, Any], source: str):
    name = image["filename"]
    if source == "teacher_uploaded":
        root = CUSTOM_VOCAB_DIR.resolve()
        path = (root / name).resolve()
        if not path.is_relative_to(root) or path.parent != root or not path.is_file():
            raise ValueError("自定义词表图片不存在或路径无效")
    else:
        root = Path(repo.vocab_images_base).resolve()
        path = repo.get_vocab_image_path(material_id, name)
        if not path:
            raise ValueError("当前教材的登记词表图片不存在")
        path = Path(path).resolve()
        if not path.is_relative_to(root) or not path.is_file():
            raise ValueError("登记词表图片路径无效")
    data = path.read_bytes()
    if not data or len(data) > _MAX_IMAGE_BYTES:
        raise ValueError("词表图片为空或超过15MB限制")
    try:
        _detect_image_type(data)
    except Exception as exc:
        raise ValueError("词表图片格式无效") from exc
    return path, data
