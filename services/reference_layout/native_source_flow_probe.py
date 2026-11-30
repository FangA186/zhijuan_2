"""Private body/table anchors whose rendered ink must remain byte-for-byte identical."""
from collections import defaultdict
from copy import deepcopy
from io import BytesIO
import math
from lxml import etree as ET
from pypdf import PdfReader
from .native_model import NS, q
from .native_linebox_probe import package, write_package, REL
from .native_linebox_grid import GRID_TOLERANCE_PT

PREFIX = 'urn:zhijuan-source-flow:'


def _top_grid_rows(rectangles, pitch):
    """Provable line rows from annotation tops when descender boxes miss the exact grid.

    LibreOffice exports one link annotation per wrapped line; a line that ends in
    descender glyphs stretches the box below its grid row, so the exact bottom check
    fails while every top still snaps to the min-box pitch. Rectangles taller than
    two rows stay unproven (possible merged multi-line boxes).
    """
    if not isinstance(pitch, (int, float)) or not math.isfinite(pitch) or pitch < 1:
        return None
    origin = max(rect[3] for rect in rectangles)
    rows = set()
    for rect in rectangles:
        if rect[3] - rect[1] > 2 * pitch:
            return None
        top = (origin - rect[3]) / pitch
        row = round(top)
        if abs(top - row) * pitch > GRID_TOLERANCE_PT or abs(row) > 5000:
            return None
        rows.add(row)
    if len(rows) < 2 or rows != set(range(min(rows), max(rows) + 1)):
        return None
    return len(rows)


def make_flow_probe(data, ids, split_ids=()):
    files, root = package(data)
    paragraphs = root.findall('.//w:p', NS)
    if len(paragraphs) != len(ids) or len(ids) != len(set(ids)):
        raise ValueError('NATIVE_SOURCE_FLOW_TOPOLOGY_CHANGED')
    rels = ET.fromstring(files['word/_rels/document.xml.rels'])
    existing = {node.get('Id') for node in rels}
    from .native_image_probe import mark_images
    mark_images(root,rels,ids,existing)
    allowed = set()
    for index, (pid, paragraph) in enumerate(zip(ids, paragraphs, strict=True)):
        if paragraph.getparent().tag not in {q('body'), q('tc')}: continue
        runs = [run for run in paragraph.findall('w:r', NS)
                if ''.join(run.xpath('./w:t/text()', namespaces=NS)).strip()]
        if not runs: continue
        rid = f'nativeSourceFlow{index}'
        if rid in existing: raise ValueError('NATIVE_SOURCE_FLOW_RELATION_COLLISION')
        ET.SubElement(rels, '{'+REL+'}Relationship', Id=rid,
            Type='http://schemas.openxmlformats.org/officeDocument/2006/relationships/hyperlink',
            Target=PREFIX+pid, TargetMode='External')
        for run in runs:
            position = paragraph.index(run); paragraph.remove(run)
            pieces=[run]
            if pid in split_ids:
                if any(child.tag not in {q('rPr'),q('t')} for child in run):
                    raise ValueError('NATIVE_SOURCE_FLOW_CHAR_PROBE_UNSUPPORTED')
                pieces=[]
                for char in ''.join(run.xpath('./w:t/text()',namespaces=NS)):
                    piece=ET.Element(q('r'));props=run.find('w:rPr',NS)
                    if props is not None:piece.append(deepcopy(props))
                    ET.SubElement(piece,q('t'),{'{http://www.w3.org/XML/1998/namespace}space':'preserve'}).text=char
                    pieces.append(piece)
            for piece in pieces:
                link = ET.Element(q('hyperlink'), {'{'+NS['r']+'}id': rid})
                link.append(piece); paragraph.insert(position, link);position+=1
        allowed.add(pid)
        if pid not in split_ids:
            from .native_probe_runs import merge_equal_style_links
            merge_equal_style_links(paragraph)
    files['word/_rels/document.xml.rels'] = ET.tostring(rels, encoding='UTF-8', xml_declaration=True, standalone=True)
    return write_package(files, root), allowed


def flow_anchors(pdf, allowed, columns):
    groups = defaultdict(list)
    for page_index, page in enumerate(PdfReader(BytesIO(pdf)).pages):
        for reference in page.get('/Annots', []):
            item = reference.get_object(); uri = (item.get('/A') or {}).get('/URI', '')
            if not isinstance(uri, str) or not uri.startswith(PREFIX): continue
            pid = uri[len(PREFIX):]
            rect = tuple(float(value) for value in item.get('/Rect', []))
            if (pid not in allowed or len(rect) != 4 or not all(math.isfinite(v) for v in rect)
                    or rect[2] <= rect[0] or rect[3] <= rect[1]):
                raise ValueError('NATIVE_SOURCE_FLOW_ANCHOR_INVALID')
            available = columns[page_index % 2]
            matches = [i for i, (a,b) in enumerate(available) if rect[0]>=a-1 and rect[2]<=b+1]
            if len(matches) != 1: continue
            groups[pid].append((page_index, matches[0], rect))
    result = {}
    for pid, entries in groups.items():
        flows = {(page,col) for page,col,_ in entries}
        if len(flows) != 1: continue
        page, column = next(iter(flows))
        result[pid] = {'page':page, 'column':column,
            'top':max(rect[3] for _,_,rect in entries),
            'bottom':min(rect[1] for _,_,rect in entries),
            'line_tops':sorted({round(rect[3],1) for _,_,rect in entries},reverse=True)}
    return result


def exact_flow_steps(data,ids):
    from .native_linebox_flow import style_layers
    files,root=package(data);result={}
    for pid,paragraph in zip(ids,root.findall('.//w:p',NS),strict=True):
        spacing={}
        for layer in style_layers(files,paragraph):
            value=layer.find('w:spacing',NS)
            if value is not None:spacing.update(value.attrib)
        if spacing.get(q('lineRule'))=='exact':
            try:step=float(spacing[q('line')])/20
            except (KeyError,ValueError):continue
            if 1<=step<=72:result[pid]=step
    return result


def flow_line_facts(pdf, allowed, columns, exact_steps=None):
    """Count source-proven line grids, including merged links across columns."""
    from .native_linebox_grid import grid_lineboxes
    groups = defaultdict(list)
    for page_index, page in enumerate(PdfReader(BytesIO(pdf)).pages):
        for reference in page.get('/Annots', []):
            item = reference.get_object(); uri = (item.get('/A') or {}).get('/URI', '')
            if not isinstance(uri,str) or not uri.startswith(PREFIX): continue
            pid = uri[len(PREFIX):]; rect = tuple(float(v) for v in item.get('/Rect', []))
            if pid not in allowed or len(rect)!=4 or not all(math.isfinite(v) for v in rect):
                raise ValueError('NATIVE_SOURCE_FLOW_ANCHOR_INVALID')
            matches=[i for i,(a,b) in enumerate(columns[page_index%2]) if rect[0]>=a-1 and rect[2]<=b+1]
            if len(matches)==1: groups[pid].append((page_index,matches[0],rect))
    result={}
    for pid,entries in groups.items():
        flows=defaultdict(list)
        for page,col,rect in entries:flows[page,col].append(rect)
        height=(exact_steps or {}).get(pid,min(rect[3]-rect[1] for _,_,rect in entries))
        counts=[];valid=True;extent_proven=True;estimated=[]
        for _,rects in sorted(flows.items()):
            grid=grid_lineboxes(rects,height)
            if 'reason' not in grid:
                counts.append(grid['line_count']);estimated.append(None);continue
            rows=_top_grid_rows(rects,height)
            if rows is None:
                from .native_probe_runs import contiguous_band_count,clipped_first_band_count
                bands=contiguous_band_count(rects) or clipped_first_band_count(rects)
                extent_proven &= bands is not None
                # 相邻行的链接框被合并成一个多行矩形时数不出行：单独记录一个估计值，
                # line_count 仍保持不可证明的 1，调用方只能在“候选更短、只需补白”时使用它。
                extent=max(rect[3] for rect in rects)-min(rect[1] for rect in rects)
                estimate=(max(1,round(extent/height)) if bands is None and height and extent<2000
                          else None)
                estimated.append(estimate)
                valid=False;counts.append(bands or grid.get('line_count',1))
            else:
                counts.append(rows);estimated.append(None)
        result[pid]={'line_count':sum(counts),'height':height,
            'uniform_height':valid,'first_flow':list(min(flows)),'last_flow':list(max(flows)),
            'flow_count':len(flows),'last_bottom':min(r[1] for r in flows[max(flows)])}
        estimated_total=sum(value if value is not None else count
                           for value,count in zip(estimated,counts))
        if any(value is not None for value in estimated) and estimated_total!=sum(counts):
            result[pid]['estimated_line_count']=estimated_total
        result[pid]['first_top']=max(r[3] for r in flows[min(flows)])
        if extent_proven:
            result[pid]['measured_extent']=sum(max(r[3] for r in rects)-min(r[1] for r in rects)
                for rects in flows.values())
    return result


from .native_source_flow_images import image_flow_failures
