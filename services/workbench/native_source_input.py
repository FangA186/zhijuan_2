"""Private native inventory from the exact source chosen by trusted normalization."""
from services.reference_layout.native_manifest import native_source_inventory, source_tree
from services.reference_layout.native_model import parts

def parser_native_input(bundle, normalization=None):
    from .native_template_workflow import native_source
    source = native_source(bundle, normalization=normalization)
    if source is None: return None
    inventory = native_source_inventory(source)
    root, paragraphs = source_tree(source)
    from services.reference_layout.native_model import q, NS, own_inline_nodes, A, R
    inventory["section_geometry"] = []
    for section in root.xpath("//w:sectPr", namespaces=NS):
        size, columns = section.find(q("pgSz")), section.find(q("cols"))
        inventory["section_geometry"].append({
            "width_twips": int(size.get(q("w"))) if size is not None and size.get(q("w")) else None,
            "height_twips": int(size.get(q("h"))) if size is not None and size.get(q("h")) else None,
            "columns": int(columns.get(q("num"), "1")) if columns is not None else None})
    for item in inventory['paragraphs']:
        position, controls = 0, []
        for node in own_inline_nodes(paragraphs[item['paragraph_id']]):
            if node.tag == q('t'): continue
            kind = 'image' if node.tag == '{'+A+'}blip' else 'tab'
            controls.append({'kind': kind, 'left_part': position, 'right_part': position+1,
                **({'relationship_id': node.get('{'+R+'}embed')} if kind == 'image' else {})})
            position += 1
        item['inline_controls'] = controls
        item['private_inline_text'] = ([] if item.get('mirror_of') else
            [''.join(node.text or '' for node in group) for group in parts(paragraphs[item['paragraph_id']])])
    from .native_parser_images import attach_private_images
    from .native_private_image_geometry import attach_private_image_geometry
    return attach_private_image_geometry(attach_private_images(inventory, source, bundle), source)

