"""Private, ink-preserving image links identify repeated equal-size picture frames."""
from io import BytesIO
import math
from lxml import etree as ET
from pypdf import PdfReader
from .native_model import NS,q
from .native_linebox_probe import REL

PREFIX='urn:zhijuan-image-flow:'


def mark_images(root,rels,ids,existing):
    for index,(pid,paragraph) in enumerate(zip(ids,root.findall('.//w:p',NS),strict=True)):
        frames=[f for f in paragraph.xpath('.//*[local-name()="inline" or local-name()="anchor"]')
                if next(f.iterancestors(q('p')),None) is paragraph]
        for ordinal,frame in enumerate(frames):
            props=next((n for n in frame if ET.QName(n).localname=='docPr'),None)
            if props is None:raise ValueError('NATIVE_IMAGE_PROBE_PROPERTIES_MISSING')
            if props.find('a:hlinkClick',NS) is not None:raise ValueError('NATIVE_IMAGE_PROBE_EXISTING_LINK')
            rid=f'nativeImageFlow{index}_{ordinal}'
            if rid in existing:raise ValueError('NATIVE_IMAGE_PROBE_RELATION_COLLISION')
            ET.SubElement(rels,'{'+REL+'}Relationship',Id=rid,
                Type='http://schemas.openxmlformats.org/officeDocument/2006/relationships/hyperlink',
                Target=PREFIX+pid+':'+str(ordinal),TargetMode='External')
            ET.SubElement(props,'{'+NS['a']+'}hlinkClick',{'{'+NS['r']+'}id':rid})
            existing.add(rid)


def image_annotations(pdf):
    result=[];seen=set()
    for page_index,page in enumerate(PdfReader(BytesIO(pdf)).pages):
        for ref in page.get('/Annots',[]):
            item=ref.get_object();uri=(item.get('/A') or {}).get('/URI','')
            if not isinstance(uri,str) or not uri.startswith(PREFIX):continue
            identifier=uri[len(PREFIX):];pid,ordinal=identifier.rsplit(':',1)
            box=[float(x) for x in item.get('/Rect',[])]
            if (identifier in seen or not pid.startswith('xml-p') or not ordinal.isdigit() or len(box)!=4
                    or any(not math.isfinite(x) for x in box) or box[2]<=box[0] or box[3]<=box[1]):
                raise ValueError('NATIVE_IMAGE_PROBE_ANCHOR_INVALID')
            seen.add(identifier);result.append({'paragraph_id':pid,'frame_ordinal':int(ordinal),'page':page_index,'bounds':box})
    return result


def matching_source_frame(bounds,page,frame_binding):
    anchors=[a for a in frame_binding.get('source_pdf_image_anchors',[]) if a['page']==page
        and all(abs(x-y)<=.5 for x,y in zip(a['bounds'],bounds,strict=True))]
    if len(anchors)!=1:return None
    anchor=anchors[0];frames=[f for f in frame_binding.get('source_frames',[]) if f['paragraph_id']==anchor['paragraph_id']]
    ordinal=anchor['frame_ordinal']
    if ordinal>=len(frames):raise ValueError('NATIVE_IMAGE_PROBE_OCCURRENCE_CHANGED')
    return {**frames[ordinal],'source_anchor_proof':'ink_identical_image_hyperlink','frame_ordinal':ordinal}
