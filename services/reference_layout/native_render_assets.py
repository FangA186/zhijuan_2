"""Trusted system assets and per-occurrence relationship cloning during rendering."""
from io import BytesIO
from zipfile import ZipFile
from lxml import etree as ET
from .native_model import NS, own_nodes


def add_public_assets(atoms, context, public_assets):
    if public_assets is None: return
    import re
    if not isinstance(public_assets, dict) or any(s!='context/student_fields'
            and not re.fullmatch(r'context/public_margin/xml-p\d+/rId\d+',s) for s in public_assets):
        raise ValueError('NATIVE_SYSTEM_ASSET_UNSUPPORTED')
    for selector, block in public_assets.items():
        if selector in context or selector in atoms or not isinstance(block, dict) or set(block) != {'asset_id','alt'}:
            raise ValueError('NATIVE_SYSTEM_ASSET_INVALID')
        if not isinstance(block['asset_id'], str) or not isinstance(block['alt'], str):
            raise ValueError('NATIVE_SYSTEM_ASSET_INVALID')
        atoms[selector] = ('asset', {'type': 'asset', **block})


class ImageOccurrences:
    def __init__(self, source):
        with ZipFile(BytesIO(source)) as package:
            relations = ET.fromstring(package.read('word/_rels/document.xml.rels'))
        self.relations = {node.get('Id'): node for node in relations}
        if len(self.relations) != len(relations): raise ValueError('NATIVE_RELATIONSHIP_DUPLICATE')
        self.ids = set(self.relations)
        self.seen, self.clones = set(), {}

    def bind(self, paragraph, rid):
        matches = [node for node in own_nodes(paragraph, './/a:blip')
                   if node.get('{'+NS['r']+'}embed') == rid]
        if len(matches) != 1:
            raise ValueError('NATIVE_IMAGE_OCCURRENCE_AMBIGUOUS')
        from .native_fresh_image_crop import clear_fresh_image_crop
        clear_fresh_image_crop(matches[0], self.relations.get(rid))
        if rid not in self.seen:
            self.seen.add(rid)
            return rid
        index = len(self.clones)+1
        cloned = 'rIdZJOccurrence'+str(index)
        while cloned in self.ids:
            index += 1; cloned = 'rIdZJOccurrence'+str(index)
        self.ids.add(cloned); self.clones[cloned] = rid
        matches[0].set('{'+NS['r']+'}embed', cloned)
        return cloned
