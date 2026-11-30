"""Four source-proven option images sharing one unchanged physical Word frame."""
from io import BytesIO
from functools import lru_cache
import posixpath
import re
from zipfile import ZipFile
from lxml import etree as ET
from .native_model import NS, R, own_nodes
from .native_selectors import flatten_selectors


def image_atoms(images):
    return flatten_selectors(list(images.values()))


@lru_cache(maxsize=64)
def atlas_proof(raw):
    from .native_option_atlas import caption_cuts
    from .image_vision import _run
    try: proof=caption_cuts(raw,lambda data:_run(data,45,True))
    except (OSError, RuntimeError, TimeoutError): proof=None
    if not proof:raise ValueError('NATIVE_OPTION_ATLAS_LABELS_UNPROVEN')
    return proof


def group_parts(source, paragraph, rid, selectors):
    if not isinstance(selectors,list) or len(selectors)!=4 or len(set(selectors))!=4:
        raise ValueError('NATIVE_IMAGE_GROUP_FOUR_CHOICES_REQUIRED')
    parsed=[re.fullmatch(r'([^/]+)/option/([A-Da-d])/0',value) for value in selectors]
    if not all(parsed) or len({m[1] for m in parsed})!=1:
        raise ValueError('NATIVE_IMAGE_GROUP_OWNER_INVALID')
    blips=own_nodes(paragraph,'.//a:blip');matches=[b for b in blips if b.get('{'+R+'}embed')==rid]
    if len(matches)!=1:raise ValueError('NATIVE_IMAGE_GROUP_OCCURRENCE_INVALID')
    crop=matches[0].getparent().find('{'+NS['a']+'}srcRect')
    if crop is not None and any(int(value) for value in crop.attrib.values()):
        raise ValueError('NATIVE_IMAGE_GROUP_CROPPED_SOURCE_UNSUPPORTED')
    with ZipFile(BytesIO(source)) as package:
        root=ET.fromstring(package.read('word/_rels/document.xml.rels'),ET.XMLParser(resolve_entities=False,no_network=True))
        rel=next((r for r in root if r.get('Id')==rid),None)
        if rel is None or rel.get('TargetMode')=='External':raise ValueError('NATIVE_IMAGE_GROUP_RELATION_INVALID')
        path=posixpath.normpath('word/'+rel.get('Target',''))
        if not path.startswith('word/media/'):raise ValueError('NATIVE_IMAGE_GROUP_PATH_INVALID')
        proof=atlas_proof(package.read(path))
    if [m[2] for m in parsed]!=proof['labels']:raise ValueError('NATIVE_IMAGE_GROUP_LABEL_ORDER_CHANGED')
    from services.workbench.native_private_image_geometry import occurrence_geometry
    extent=occurrence_geometry(paragraph,matches[0],blips)['display_extent_emu']
    width,height=proof['image_size_px'];cx,cy=extent['cx'],extent['cy']
    return [{'selector':selector,'label':label,'left_ratio':left/width,'right_ratio':right/width,
             'caption_top_ratio':proof['caption_top_ratio'],
             'frame_points':[cx*(right-left)/width/12700,cy/12700],
             'aspect_ratio':round(cx*(right-left)/width/cy,3)}
            for selector,label,left,right in zip(selectors,proof['labels'],proof['cuts_px'],proof['cuts_px'][1:])]
