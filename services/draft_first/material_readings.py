"""Read each supplementary PDF image page once before composing the draft."""
from services.requirements.sources import chunks, MAX_SOURCE_CHARS

ROLE = 'material_image_reader'


def next_page(job):
    readings = job.get('material_readings', {})
    for row in job['input'].get('vision') or []:
        if 'pdf_origin' in row and row['asset_id'] not in readings:
            return row
    return None


def reading_request(job, row):
    origin = row['pdf_origin']
    prefix = f'file:{origin["file_id"]}:p{origin["page"]}:'
    text = ''.join(s['text'] for s in job['input']['sources'] if s['id'].startswith(prefix))
    return {'asset_id': row['asset_id'], 'page': origin['page'], 'native_text': text}


def accept_reading(job, row, candidate):
    origin = row['pdf_origin']
    location = f'{origin["filename"]} 第 {origin["page"]} 页'
    if not isinstance(candidate, dict) or candidate.get('asset_id') != row['asset_id']:
        raise ValueError(f'{location}未返回对应的图片内容，请核对该页后重试')
    content = candidate.get('content')
    if candidate.get('status') != 'read' or not isinstance(content, str) or not content.strip():
        raise ValueError(f'{location}的图片未能读清，请提供清晰版本或核对后的完整文字')
    parsed = chunks('image:' + row['asset_id'], content.strip(), location + '（AI读图）')
    readings = {**job.get('material_readings', {}), row['asset_id']: parsed}
    if sum(len(s['text']) for group in [job['input']['sources'], *readings.values()]
           for s in group) > MAX_SOURCE_CHARS:
        raise ValueError(f'{location}读图后材料超出完整处理容量，请拆分资料')
    return readings
