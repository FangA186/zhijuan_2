"""Bind and reproduce finite public margin artwork by immutable source occurrence."""
from functools import lru_cache
from io import BytesIO
from zipfile import ZipFile
import hashlib,posixpath
from lxml import etree as ET
from PIL import Image
from services.reference_layout.native_model import NS
from services.reference_layout.native_manifest import source_tree

PREFIX='context/public_margin/'


@lru_cache(maxsize=16)
def _proof(raw):
    from services.reference_layout.native_hatched_margin import prove_hatched_margin
    from services.reference_layout.native_identity_margin import prove_identity_margin
    for validate in (prove_hatched_margin,prove_identity_margin):
        try:return validate(raw)
        except ValueError:pass
    return None


@lru_cache(maxsize=8)
def public_margin_images(source):
    _,paragraphs=source_tree(source);proofs=[]
    with ZipFile(BytesIO(source)) as archive:
        relations={r.get('Id'):r for r in ET.fromstring(archive.read('word/_rels/document.xml.rels'))}
        for pid,node in paragraphs.items():
            for rid in node.xpath('.//a:blip/@r:embed',namespaces=NS):
                relation=relations.get(rid)
                if relation is None or relation.get('TargetMode'):continue
                target=posixpath.normpath('word/'+relation.get('Target',''))
                if not target.startswith('word/media/'):continue
                raw=archive.read(target)
                try:
                    with Image.open(BytesIO(raw)) as image:
                        if not .1<=image.width/image.height<=.3 or image.height<500:continue
                    proof=_proof(raw)
                except (OSError,ValueError):continue
                if proof:
                    proofs.append({**proof,'validator':'native-public-margin.v1',
                        'source_sha256':hashlib.sha256(source).hexdigest(),'image_sha256':hashlib.sha256(raw).hexdigest(),
                        'paragraph_id':pid,'relationship_id':rid,'selector':PREFIX+pid+'/'+rid})
    return proofs


def compile_public_margins(source,bindings):
    uses=[(e['paragraph_id'],rid,s) for e in bindings for rid,s in e.get('images',{}).items()
          if isinstance(s,str) and s.startswith(PREFIX)]
    if not uses:return []
    proofs=public_margin_images(source)
    if uses!=[(p['paragraph_id'],p['relationship_id'],p['selector']) for p in proofs]:
        raise ValueError('NATIVE_PUBLIC_MARGIN_SOURCE_CHANGED')
    return proofs
