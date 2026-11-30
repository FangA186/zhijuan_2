"""Split source option atlases only at white gutters; retain all original pixels."""
from copy import deepcopy
from io import BytesIO
import hashlib
import posixpath
from zipfile import ZipFile, ZIP_DEFLATED
from lxml import etree as ET
from PIL import Image
from .native_model import NS, R

WP='http://schemas.openxmlformats.org/drawingml/2006/wordprocessingDrawing'


def _ocr_caption(image, recognize):
    width,height=image.size;top=int(height*.8);strip=image.crop((0,top,width,height));observations=[]
    for scale in (4,6):
        enlarged=strip.resize((width*scale,(height-top)*scale));buf=BytesIO();enlarged.save(buf,format='PNG')
        rows=recognize(buf.getvalue())['orientations'][0]['text']
        if len(rows)!=4 or any(row['text'].strip() not in 'ABCDabcd' or len(row['text'].strip())!=1 for row in rows):return None
        rows=sorted(rows,key=lambda row:row['bbox'][0]);labels=[row['text'].strip() for row in rows]
        if labels not in [list('ABCD'),list('abcd')]:return None
        centers=[(row['bbox'][0]+row['bbox'][2]/2)*width for row in rows]
        if any(b-a<width*.15 for a,b in zip(centers,centers[1:])):return None
        observations.append((labels,centers))
    if observations[0][0]!=observations[1][0] or any(abs(a-b)>2 for a,b in zip(observations[0][1],observations[1][1])):return None
    return {'labels':observations[0][0],'centers':observations[0][1],
            'caption_top_ratio':top/height,'method':'two-scale-ocr-v1'}


def caption_cuts(raw, recognize):
    image=Image.open(BytesIO(raw)).convert('RGB');width,height=image.size
    if width<160 or height<30 or not 2.8<=width/height<=10:return None
    from .native_option_glyphs import recognize_caption
    caption=recognize_caption(image) or _ocr_caption(image,recognize)
    if not caption:return None
    pixels=image.load();white=[x for x in range(width) if all(min(pixels[x,y])>=245 for y in range(height))]
    cuts=[0]
    for a,b in zip(caption['centers'],caption['centers'][1:]):
        candidates=[x for x in white if a+width*.05<x<b-width*.05 and x-1 in white and x+1 in white]
        if not candidates:return None
        cuts.append(min(candidates,key=lambda x:abs(x-(a+b)/2)))
    cuts.append(width)
    return {**caption,'cuts_px':cuts,'image_size_px':[width,height],
            'source_image_sha256':hashlib.sha256(raw).hexdigest()}


def split_option_atlases(source, *, recognize, selected_rids=None, use_source_crop=False):
    with ZipFile(BytesIO(source)) as package:entries={name:package.read(name) for name in package.namelist()}
    parser=ET.XMLParser(resolve_entities=False,no_network=True)
    root=ET.fromstring(entries['word/document.xml'],parser);rels=ET.fromstring(entries['word/_rels/document.xml.rels'],parser)
    by_rid={row.get('Id'):row for row in rels};blips=root.xpath('//a:blip',namespaces=NS)
    next_id=max([int(n.get('id','0')) for n in root.iter() if ET.QName(n).localname in {'docPr','cNvPr'}]+[0])+1
    proofs=[];objects=[]
    for blip in list(blips):
        rid=blip.get('{'+R+'}embed')
        if selected_rids is not None and rid not in selected_rids:continue
        if sum(b.get('{'+R+'}embed')==rid for b in blips)!=1:continue
        inline=next((p for p in blip.iterancestors() if p.tag=='{'+WP+'}inline'),None)
        if inline is None:continue
        drawing=inline.getparent();extent=inline.find('{'+WP+'}extent')
        relation=by_rid.get(rid)
        if relation is None or relation.get('TargetMode')=='External':continue
        target=posixpath.normpath('word/'+relation.get('Target',''))
        if not target.startswith('word/media/') or not target.endswith('.png'):continue
        crop=blip.getparent().find('{'+NS['a']+'}srcRect')
        if crop is not None and any(int(v) for v in crop.attrib.values()):continue
        raw=entries[target];proof=caption_cuts(raw,recognize)
        if not proof:continue
        width,height=proof['image_size_px'];cx,cy=int(extent.get('cx')),int(extent.get('cy'))
        image=Image.open(BytesIO(raw)).convert('RGB');assembled=Image.new('RGB',image.size)
        frames=[];parent=drawing.getparent();position=parent.index(drawing)
        for index,(left,right,label) in enumerate(zip(proof['cuts_px'],proof['cuts_px'][1:],proof['labels'])):
            tile=image.crop((left,0,right,height));assembled.paste(tile,(left,0));buf=BytesIO();tile.save(buf,format='PNG');tile_raw=buf.getvalue()
            newrid='rIdZJChoice'+hashlib.sha256((rid+str(index)).encode()).hexdigest()[:12]
            if newrid in by_rid:raise ValueError('NATIVE_ATLAS_RELATION_COLLISION')
            name='word/media/'+newrid+'.png';entries[name]=raw if use_source_crop else tile_raw
            rel=deepcopy(relation);rel.set('Id',newrid);rel.set('Target',name.removeprefix('word/'));rels.append(rel)
            item=deepcopy(drawing);newcx=round(cx*right/width)-round(cx*left/width)
            for node in item.iter():
                local=ET.QName(node).localname
                if local=='blip':node.set('{'+R+'}embed',newrid)
                if local=='extent' and node.tag.startswith('{'+WP):node.set('cx',str(newcx))
                if node.tag=='{'+NS['a']+'}ext' and node.getparent().tag=='{'+NS['a']+'}xfrm':node.set('cx',str(newcx))
                if local in {'docPr','cNvPr'}:node.set('id',str(next_id));next_id+=1
            if use_source_crop:
                image_blip=item.xpath('.//a:blip',namespaces=NS)[0]
                fill=image_blip.getparent()
                old_crop=fill.find('{'+NS['a']+'}srcRect')
                if old_crop is not None:fill.remove(old_crop)
                clip=ET.Element('{'+NS['a']+'}srcRect')
                clip.set('l',str(round(left/width*100000)));clip.set('r',str(round((width-right)/width*100000)))
                clip.set('t','0');clip.set('b','0');fill.insert(fill.index(image_blip)+1,clip)
            parent.insert(position+index,item)
            frames.append({'relationship_id':newrid,'label':label,'crop_px':[left,0,right,height],
                           'caption_top_ratio':proof['caption_top_ratio'],'extent_emu':[newcx,cy]})
            objects.append({'relationship_id':newrid,'original_media_sha256':proof['source_image_sha256'],
                'normalized_media_sha256':hashlib.sha256(raw if use_source_crop else tile_raw).hexdigest()})
        if assembled.tobytes()!=image.tobytes():raise ValueError('NATIVE_ATLAS_PIXEL_COVERAGE_FAILED')
        parent.remove(drawing);proofs.append({**proof,'original_relationship_id':rid,'tiles':frames})
    if not proofs:return source,{'option_atlases':[],'objects':[]}
    entries['word/document.xml']=ET.tostring(root,xml_declaration=True,encoding='UTF-8',standalone=True)
    entries['word/_rels/document.xml.rels']=ET.tostring(rels,xml_declaration=True,encoding='UTF-8',standalone=True)
    output=BytesIO()
    with ZipFile(output,'w',ZIP_DEFLATED) as package:
        for name in sorted(entries):package.writestr(name,entries[name])
    return output.getvalue(),{'option_atlases':proofs,'objects':objects}
