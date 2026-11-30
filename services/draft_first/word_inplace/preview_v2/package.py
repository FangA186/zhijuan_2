"""Assemble the preview package: template parts kept, footer page fields updated."""
from io import BytesIO
from hashlib import sha256


def page_overrides(source, index):
    from ..evidence import footer_parts
    from ..page_fields import apply_fields, plan_fields
    parts = footer_parts(source, index)
    operations = plan_fields(parts)
    return apply_fields(parts, operations) if operations else {}


def package(source, document, content, layout, overrides):
    from ..package import word_inplace_package
    from ..evidence import footer_parts
    parts = footer_parts(source, layout['index'])
    final = {name: overrides.get(name, raw) for name, raw in parts.items()}
    footer_hashes = {name: sha256(raw).hexdigest() for name, raw in final.items()}
    plan = {'preserve': {'footer_hashes': footer_hashes,
                         'header_hashes': layout['index']['header_hashes']}}
    return word_inplace_package(source, document.element, content, plan, overrides)


def to_docx(source, document, content, layout, overrides, bound=None):
    from ..package import write_package
    if any(node['kind'] == 'image' and node.get('asset') for node in content['nodes']):
        from ..image_parts import generated_image_parts
        overrides = {**overrides, **generated_image_parts(document)}
    package_data = package(source, document, content, layout, overrides)
    buffer = BytesIO()
    write_package(package_data, buffer)
    from services.draft_first.template_fonts import apply_font_profile
    return apply_font_profile(buffer.getvalue())
