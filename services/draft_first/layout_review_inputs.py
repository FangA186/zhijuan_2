"""Build bounded page-image batches for the layout visual reviewer."""
import base64
from hashlib import sha256
from io import BytesIO
from pypdf import PdfReader
from PIL import Image
from services.api.settings import settings

MAX_BATCHES = 6
WIDTHS = (1100, 960, 840, 760)
QUALITIES = (72, 62, 52, 44)


def _page_count(pdf, label):
    try:
        document = PdfReader(BytesIO(pdf))
        count = len(document.pages)
    except Exception as exc:
        raise ValueError(f'{label}PDF无法读取，不能逐页复核') from exc
    if document.is_encrypted or not 1 <= count <= 100:
        raise ValueError(f'{label}PDF页数无效或已加密')
    return count


def review_plans(source_pdf, output_pdf, max_images=None):
    """All pages, never a silent subset; too many pages must stop explicitly."""
    limit = int(max_images or settings.vision_max_images)
    source_count = _page_count(source_pdf, '原卷')
    output_count = _page_count(output_pdf, '新卷')
    if source_count < 1 or source_count > limit - 1:
        raise ValueError(f'原卷共{source_count}页，超出单次视觉上限{limit}页，未丢页并停止复核')
    per_batch = limit - source_count
    plans, start = [], 1
    while start <= output_count:
        end = min(start + per_batch - 1, output_count)
        plans.append({'index': len(plans) + 1,
                      'source_pages': list(range(1, source_count + 1)),
                      'output_pages': list(range(start, end + 1))})
        start = end + 1
    if len(plans) > MAX_BATCHES:
        raise ValueError(f'新卷共{output_count}页，超出{MAX_BATCHES}批复核上限，未丢页并停止复核')
    for plan in plans:
        plan['total_batches'] = len(plans)
    return plans, source_count, output_count


def _render_jpeg(pdfium, pdf, page, width, quality):
    document = pdfium.PdfDocument(BytesIO(pdf))
    try:
        source = document[page - 1]
        scale = float(width) / float(source.get_width())
        bitmap = source.render(scale=scale)
        try:
            image = bitmap.to_pil().convert('RGB')
        finally:
            bitmap.close()
            source.close()
    finally:
        document.close()
    buffer = BytesIO()
    image.save(buffer, 'JPEG', quality=quality, optimize=True)
    return buffer.getvalue()


def _image(paragraph_id, data):
    return {'paragraph_id': paragraph_id, 'relationship_id': paragraph_id,
            'sha256': sha256(data).hexdigest(), 'media_type': 'image/jpeg',
            'data_base64': base64.b64encode(data).decode('ascii')}


def build_vision_inputs(source_pdf, output_pdf, plan):
    """Rasterize exactly this batch; total decoded bytes stay under the SDK cap."""
    try:
        import pypdfium2 as pdfium
    except ImportError as exc:
        raise ValueError('PDF页面复核渲染器不可用') from exc
    last = None
    for width, quality in zip(WIDTHS, QUALITIES):
        try:
            source = [_render_jpeg(pdfium, source_pdf, page, width, quality)
                      for page in plan['source_pages']]
            output = [_render_jpeg(pdfium, output_pdf, page, width, quality)
                      for page in plan['output_pages']]
        except Exception as exc:
            raise ValueError('PDF页面未能完整渲染为复核图片，停止复核') from exc
        total = sum(len(data) for data in source + output)
        last = total
        if total <= min(settings.vision_max_bytes * 0.85, 5_100_000):
            images = [_image(f'原卷-第{page}页', data) for page, data in zip(plan['source_pages'], source)]
            images += [_image(f'新卷-第{page}页', data) for page, data in zip(plan['output_pages'], output)]
            return images
    raise ValueError(f'本批页图共{last}字节，超过视觉输入上限，未丢页并停止复核')


def build_payload(plan, source_count, output_count, allowed, *, content_revision,
                  candidate_sha256, repair_rounds, previous_issues, mechanical_issues,
                  material_paths, render_context=None):
    review_only = allowed.get('review_only') is True
    instruction = ('逐页对照本批原卷与新卷页图；source_pages_checked与output_pages_checked必须精确等于本批页码。')
    if review_only:
        instruction += ('只报告影响内容完整、阅读、作答或模板结构的问题，禁止写入编辑文件。'
                        '普通换行、短尾行或独立括号无需调整；同角色字号继承原卷，以教师明确设置为例外。'
                        '全部页已核对且无实质问题时返回PASS；有实质问题时返回REVIEW，注明位置和观察到的影响。')
    else:
        instruction += ('需要修改时使用隔离文件工具写入layout_edits.json，只能使用visual_edit_contract中的目标与范围；'
                        '不得改动题干、答案、分值、图片或隐私字段。没有问题返回PASS；有无法修复的问题返回REVIEW并在issues写清页码。')
    return {
        'fidelity_policy': 'original_word_inplace' if review_only else 'major_layout_v1',
        'render_context': render_context or {},
        'review_batch': {'index': plan['index'], 'total': plan['total_batches'],
                         'source_pages': plan['source_pages'],
                         'output_pages': plan['output_pages']},
        'page_counts': {'source': source_count, 'output': output_count},
        'visual_edit_contract': allowed,
        'content_revision': content_revision,
        'candidate_sha256': candidate_sha256,
        'repair_rounds_applied': repair_rounds,
        'previous_issues': previous_issues or [],
        'mechanical_issues': mechanical_issues or [],
        'material_paths': material_paths or [],
        'instruction': instruction,
    }
