"""Clone only an existing internal image relationship, never an external target."""
import copy
import re
from .native_package import resolve


def clone_image_relationships(relationships, clones, package):
    if not isinstance(clones, dict): raise ValueError('NATIVE_IMAGE_CLONES_INVALID')
    index = {node.get('Id'): node for node in relationships}
    if len(index) != len(relationships): raise ValueError('NATIVE_RELATIONSHIP_DUPLICATE')
    for new_id, original_id in clones.items():
        if (not isinstance(new_id, str) or not re.fullmatch(r'rIdZJOccurrence[1-9][0-9]*', new_id)
                or new_id in index or original_id not in index or original_id in clones):
            raise ValueError('NATIVE_IMAGE_CLONES_INVALID')
        original = index[original_id]
        if (original.get('TargetMode') not in {None, 'Internal'}
                or original.get('Type') != 'http://schemas.openxmlformats.org/officeDocument/2006/relationships/image'
                or set(original.attrib) - {'Id','Target','Type','TargetMode'}):
            raise ValueError('NATIVE_IMAGE_CLONE_SOURCE_UNSAFE')
        target = resolve('word/document.xml', original.get('Target', ''))
        if not target.startswith('word/media/') or target not in package:
            raise ValueError('NATIVE_IMAGE_CLONE_SOURCE_UNSAFE')
        clone = copy.deepcopy(original); clone.set('Id', new_id)
        relationships.append(clone); index[new_id] = clone
