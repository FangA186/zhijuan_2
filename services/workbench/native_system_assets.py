"""System-only form image admission, separate from generated question diagrams."""
import hashlib
from services.reference_layout.native_manifest import digest

SELECTOR = 'context/student_fields'


def _compile_student_forms(source, bundle, bindings):
    uses = [(entry['paragraph_id'], rid) for entry in bindings
            for rid, selector in entry.get('images', {}).items() if selector == SELECTOR]
    from .native_binding_input_forms import system_form_images
    proofs = system_form_images(source, bundle)
    expected = [(proof['paragraph_id'], proof['relationship_id']) for proof in proofs]
    if not proofs and not uses:
        return []
    if len(proofs) != 1 or uses != expected:
        raise ValueError('NATIVE_SYSTEM_FORM_SOURCE_NOT_PROVEN')
    from services.reference_layout.native_selectors import flatten_selectors
    if any(SELECTOR in flatten_selectors(entry['selectors']) for entry in bindings):
        raise ValueError('NATIVE_SYSTEM_FORM_TEXT_SELECTOR_FORBIDDEN')
    return proofs


def compile_system_assets(source, bundle, bindings):
    from .native_public_margins import compile_public_margins
    return _compile_student_forms(source,bundle,bindings)+compile_public_margins(source,bindings)


def system_assets_identity(source, bundle, record):
    assets = compile_system_assets(source, bundle, record['manifest']['entries'])
    if assets != record.get('system_assets', []):
        raise ValueError('NATIVE_SYSTEM_FORM_RECORD_CHANGED')
    return {'system_assets_digest': digest(assets)} if assets else {}


def public_system_assets(record):
    from .native_binding_input_forms_render import render_system_student_fields
    blocks, pixels = {}, {}
    for proof in record.get('system_assets', []):
        selector = proof.get('selector')
        from .native_public_margins import PREFIX
        margin = isinstance(selector,str) and selector.startswith(PREFIX)
        if (selector != SELECTOR and not margin) or selector in blocks:
            raise ValueError('NATIVE_SYSTEM_FORM_SELECTOR_INVALID')
        if margin:
            from services.reference_layout.native_margin_render import render_public_margin
            data = render_public_margin(proof)
        else: data = render_system_student_fields(proof)
        asset_id = 'system-form-' + hashlib.sha256(data).hexdigest()
        alt = '公共装订栏（空白）' if margin else '学生信息填写栏'
        blocks[selector] = {'asset_id': asset_id, 'alt': alt}
        pixels[(asset_id, alt)] = data
    from services.diagram_assets import load_native_diagram_png
    def resolve(asset_id, alt):
        if asset_id.startswith('system-form-'):
            if (asset_id, alt) not in pixels:
                raise ValueError('NATIVE_SYSTEM_FORM_ASSET_INVALID')
            return pixels[(asset_id, alt)]
        return load_native_diagram_png(asset_id, alt)
    return blocks, resolve
