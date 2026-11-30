"""Bounded local page images for visual template reading; never reuse them as student content."""
from io import BytesIO
from PIL import Image, ImageOps
from pypdf import PdfReader, PdfWriter


def image_paper_width(size, dpi):
    # Respect scanner DPI only when it identifies an ordinary A4/A3 sheet.
    if isinstance(dpi, (tuple, list)) and len(dpi) == 2 and all(isinstance(v, (int, float)) and 72 <= v <= 1200 for v in dpi):
        width, height = size[0] * 72 / dpi[0], size[1] * 72 / dpi[1]
        for w, h in ((595.28, 841.89), (841.89, 595.28), (841.89, 1190.55), (1190.55, 841.89)):
            if abs(width - w) < 6 and abs(height - h) < 6:
                return w, None
    return (841.89 if size[0] > size[1] else 595.28), '图片缺少可靠纸张尺寸，按A4宽度及原长宽比重建，请核对印刷尺寸'


def as_pdf(raw, media):
    if media == 'application/pdf':
        reader = PdfReader(BytesIO(raw), strict=True)
        if reader.is_encrypted or not 1 <= len(reader.pages) <= 16:
            raise ValueError('模板PDF须未加密且为1至16页')
        return raw
    if media not in {'image/png', 'image/jpeg'}:
        raise ValueError('请选择Word、PDF或PNG/JPG图片模板')
    with Image.open(BytesIO(raw)) as image:
        if image.width * image.height > 40_000_000:
            raise ValueError('模板图片超过4000万像素')
        dpi = image.info.get('dpi')
        image = ImageOps.exif_transpose(image).convert('RGB')
        width_pt, _ = image_paper_width(image.size, dpi)
        if not .35 < image.width / image.height < 3:
            raise ValueError('图片长宽比不适合试卷，请上传完整单页扫描图')
        output = BytesIO()
        image.save(output, format='PDF', resolution=image.width * 72 / width_pt)
        return output.getvalue()


def visual_pages(raw, media, store, namespace):
    from services.template_search.preview import render_pdf_page
    pdf = as_pdf(raw, media)
    reader = PdfReader(BytesIO(pdf), strict=True)
    sizes = []
    for page in reader.pages:
        size = [round(float(page.mediabox.width), 2), round(float(page.mediabox.height), 2)]
        rotation = int(page.rotation) % 360
        if rotation not in {0, 90, 180, 270}:
            raise ValueError('PDF旋转角度不受支持，请先校正页面')
        sizes.append(size[::-1] if rotation in {90, 270} else size)
    if any(size != sizes[0] for size in sizes):
        raise ValueError('模板各页纸张尺寸不同，请统一页面尺寸后上传')
    refs, total = [], 0
    for number in range(1, len(sizes) + 1):
        image = Image.open(BytesIO(render_pdf_page(pdf, number))).convert('RGB')
        image.thumbnail((1600, 1600))
        output = BytesIO(); image.save(output, format='JPEG', quality=85)
        total += len(output.getvalue())
        if total > 6 * 1024 * 1024:
            raise ValueError('模板页图合计超过6MB，请压缩或减少页数')
        ref = store.save(namespace, f'layout-page-{number}.jpg', output.getvalue(), 'image/jpeg')
        refs.append({**ref, 'page': number})
    if sum(r.get('byte_length', 0) for r in refs) > 6 * 1024 * 1024:
        raise ValueError('模板页图合计超过6MB，请压缩或减少页数')
    assumption = None
    if media.startswith('image/'):
        with Image.open(BytesIO(raw)) as image:
            _, assumption = image_paper_width(ImageOps.exif_transpose(image).size, image.info.get('dpi'))
    return {'pages': refs, 'page_size_pt': sizes[0], 'page_count': len(sizes),
            'image_paper_assumption': assumption}
