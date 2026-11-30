"""Exact whole-paragraph glyph fallback for a missing private PDF URI anchor."""
from collections import defaultdict
import pypdfium2 as pdfium
from .native_linebox_probe import package
from .native_model import NS,q


def _text(paragraph):
    if paragraph.getparent().tag not in {q('body'),q('tc')}:
        raise ValueError('NATIVE_SOURCE_FLOW_GLYPH_PARENT_UNSUPPORTED')
    values=paragraph.xpath('./w:r/w:t/text()',namespaces=NS)
    text=''.join(''.join(values).split())
    if len(text)<10 or any(ord(c)>65535 for c in text):
        raise ValueError('NATIVE_SOURCE_FLOW_GLYPH_FULL_TEXT_UNSUPPORTED')
    return text


def locate_whole_paragraphs(data,pdf,missing,ids,columns,steps):
    _,root=package(data);paragraphs=dict(zip(ids,root.findall('.//w:p',NS),strict=True))
    patterns={pid:_text(paragraphs[pid]) for pid in missing}
    all_text={pid:''.join(''.join(p.xpath('./w:r/w:t/text()',namespaces=NS)).split()) for pid,p in paragraphs.items()}
    for pid,pattern in patterns.items():
        if any(other!=pid and pattern in text for other,text in all_text.items()):
            raise ValueError('NATIVE_SOURCE_FLOW_GLYPH_XML_IDENTITY_AMBIGUOUS')
    matches=defaultdict(list)
    with pdfium.PdfDocument(pdf) as document:
        for page_index,page in enumerate(document):
            textpage=page.get_textpage();chars=[];positions=[]
            try:
                for index in range(textpage.count_chars()):
                    char=textpage.get_text_range(index,1)
                    if len(char)!=1 or char.isspace():continue
                    chars.append(char);positions.append(index)
                content=''.join(chars)
                for pid,pattern in patterns.items():
                    start=content.find(pattern)
                    while start>=0:
                        boxes=[textpage.get_charbox(positions[i]) for i in range(start,start+len(pattern))]
                        matches[pid].append((page_index,boxes))
                        start=content.find(pattern,start+1)
            finally:textpage.close()
    result={}
    for pid,pattern in patterns.items():
        if len(matches[pid])!=1:
            raise ValueError('NATIVE_SOURCE_FLOW_GLYPH_MATCH_NOT_UNIQUE')
        step=steps.get(pid)
        page_index,boxes=matches[pid][0];flows=defaultdict(list)
        for left,bottom,right,top in boxes:
            if right<=left or top<=bottom:
                raise ValueError('NATIVE_SOURCE_FLOW_GLYPH_EMPTY_INK')
            candidates=[i for i,(a,b) in enumerate(columns[page_index%2]) if left>=a-1 and right<=b+1]
            if len(candidates)!=1:raise ValueError('NATIVE_SOURCE_FLOW_GLYPH_COLUMN_UNPROVEN')
            flows[page_index,candidates[0]].append((left,bottom,right,top))
        line_count=0
        if step is None:
            if len(flows)!=1 or paragraphs[pid].getparent().tag!=q('body'):
                raise ValueError('NATIVE_SOURCE_FLOW_GLYPH_SINGLE_LINE_UNPROVEN')
            rects=next(iter(flows.values()))
            ink_height=max(b[3] for b in rects)-min(b[1] for b in rects)
            glyph_height=max(b[3]-b[1] for b in rects)
            if ink_height>glyph_height*1.5 or max(b[1] for b in rects)>=min(b[3] for b in rects):
                raise ValueError('NATIVE_SOURCE_FLOW_GLYPH_SINGLE_LINE_UNPROVEN')
            result[pid]={'line_count':1,'height':None,'uniform_height':False,
                'first_flow':list(min(flows)),'last_flow':list(max(flows)),'flow_count':1,
                'last_bottom':min(b[1] for b in rects),
                'measurement':'unique_whole_paragraph_single_ink_band_location_only',
                'matched_character_count':len(pattern)}
            continue
        for rects in flows.values():
            centers=[]
            for rect in sorted(rects,key=lambda b:-b[3]):
                center=(rect[1]+rect[3])/2
                if not any(abs(center-current)<step*.45 for current in centers):centers.append(center)
            if any(abs(abs(a-b)/step-round(abs(a-b)/step))*step>.5
                   for a,b in zip(centers,centers[1:])):
                raise ValueError('NATIVE_SOURCE_FLOW_GLYPH_GRID_UNPROVEN')
            line_count+=len(centers)
        result[pid]={'line_count':line_count,'height':step,'uniform_height':True,
            'first_flow':list(min(flows)),'last_flow':list(max(flows)),'flow_count':len(flows),
            'last_bottom':min(b[1] for b in flows[max(flows)]),
            'measurement':'unique_whole_paragraph_visible_glyphs','matched_character_count':len(pattern)}
    return result
