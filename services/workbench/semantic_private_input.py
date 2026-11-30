"""Minimize semantic correction evidence to frozen retained student containers."""


def retained_images(record):
    return {(entry['paragraph_id'], rid) for entry in record.get('manifest', {}).get('entries', [])
            if entry['action'] != 'exclude' for rid in entry.get('images', {})}


def minimize_semantic_input(payload, record):
    actions = {entry['paragraph_id']: entry['action'] for entry in record.get('manifest', {}).get('entries', [])}
    images = retained_images(record)
    for paragraph in payload.get('native_source', {}).get('paragraphs', []):
        pid = paragraph['paragraph_id']
        paragraph['frozen_action'] = actions.get(pid, 'unmapped')
        if paragraph['frozen_action'] in {'exclude', 'blank', 'unmapped'}:
            paragraph.pop('private_inline_text', None)
            paragraph.pop('private_images', None)
        elif 'private_images' in paragraph:
            paragraph['private_images'] = [image for image in paragraph['private_images']
                if (pid, image['relationship_id']) in images]
    payload.pop('source_segments', None)
    return payload
