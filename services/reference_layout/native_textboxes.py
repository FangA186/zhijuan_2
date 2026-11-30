"""Trusted static-textbox alternatives; mirrors never allocate public atoms."""
from .native_model import NS, own_nodes, q
from .native_textbox_policy import MC, V, WPS, static_tree, content_signature
from .native_textbox_geometry import compare_frame, vml_frame


def textbox_mirrors(root):
    mirrors, approved_picts, approved_boxes = {}, set(), set()
    for alternate in root.iter('{'+MC+'}AlternateContent'):
        contents = alternate.findall('.//w:txbxContent', NS)
        if not contents: continue
        static_tree(alternate)
        children = list(alternate)
        if [n.tag for n in children] != ['{'+MC+'}Choice', '{'+MC+'}Fallback']:
            raise ValueError('NATIVE_TEXTBOX_ALTERNATIVES_UNSUPPORTED')
        choice, fallback = children
        canonical = choice.findall('.//w:txbxContent', NS)
        mirror = fallback.findall('.//w:txbxContent', NS)
        shapes = fallback.findall('.//{'+V+'}shape')
        picts = fallback.findall('.//w:pict', NS)
        if len(canonical) != 1 or len(mirror) != 1 or len(shapes) != 1 or len(picts) != 1:
            raise ValueError('NATIVE_TEXTBOX_ALTERNATIVES_UNSUPPORTED')
        compare_frame(choice, shapes[0])
        left, right = list(canonical[0]), list(mirror[0])
        if not left or len(left) != len(right) or any(n.tag != q('p') for n in left+right):
            raise ValueError('NATIVE_TEXTBOX_CONTENT_UNSUPPORTED')
        for a, b in zip(left, right, strict=True):
            if content_signature(a) != content_signature(b):
                raise ValueError('NATIVE_TEXTBOX_ALTERNATIVE_CONTENT_MISMATCH')
            mirrors[b] = a
        approved_boxes.update(contents); approved_picts.update(picts)
    # A lone pure VML textbox has no duplicate representation to consume.
    for pict in root.iter(q('pict')):
        if pict in approved_picts: continue
        static_tree(pict)
        boxes = pict.findall('.//w:txbxContent', NS)
        shapes = pict.findall('.//{'+V+'}shape')
        if len(boxes) != 1 or len(shapes) != 1 or any(n.tag != q('p') for n in boxes[0]):
            raise ValueError('NATIVE_TEXTBOX_PICT_UNSUPPORTED')
        vml_frame(shapes[0]); approved_boxes.update(boxes)
    if any(box not in approved_boxes for box in root.iter(q('txbxContent'))):
        raise ValueError('NATIVE_TEXTBOX_DRAWING_UNSUPPORTED')
    return mirrors


def owns_textbox(node):
    return bool(own_nodes(node, './/w:txbxContent'))


def guard_holder(node, action):
    if owns_textbox(node) and action != 'replace':
        raise ValueError('NATIVE_TEXTBOX_HOLDER_MUST_REPLACE')


def mirror_text(root, mirrors):
    import copy
    for target, canonical in mirrors.items():
        if canonical.getparent() is None or target.getparent() is None:
            raise ValueError('NATIVE_TEXTBOX_MIRROR_REMOVED')
        # Source formatting signatures agreed. Copy only rendered text runs,
        # including new linebreak/emphasis; target paragraph geometry stays intact.
        for child in list(target):
            if child.tag == q('r'): target.remove(child)
        for child in canonical:
            if child.tag == q('r'):
                if any(n.tag not in {q('rPr'),q('t'),q('br')} for n in child):
                    raise ValueError('NATIVE_TEXTBOX_RENDERED_RUN_UNSUPPORTED')
                target.append(copy.deepcopy(child))


def strip_auto_binding_metadata(entry):
    """Parser proposals cannot assert trusted node fingerprints or mirror identities."""
    return {key: value for key, value in entry.items() if key not in {'node_hash', 'mirror_of', 'fixed_option_labels'}}


def sanitize_textbox_ids(root):
    """Shape identifiers are non-visible source metadata, never student content."""
    for index, shape in enumerate(root.iter('{'+V+'}shape'), 1):
        shape.set('id', f'student-textbox-{index}')
