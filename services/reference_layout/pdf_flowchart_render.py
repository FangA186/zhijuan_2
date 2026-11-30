"""Fresh public mind-map labels inside verified source node/arrow frames."""
from io import BytesIO
import math
from PIL import Image,ImageDraw
from services.diagram_public_render import validate_spec,_font,_require_glyphs


def render_source_flowchart(spec,geometry,frame):
    validate_spec(spec)
    if spec.get('kind')!='mind_map' or len(spec['nodes'])!=geometry['node_count']:raise ValueError('PDF_FLOWCHART_PUBLIC_KIND_CHANGED')
    indexes={n['id']:i for i,n in enumerate(spec['nodes'])}
    edges=[[indexes[e['from']],indexes[e['to']]] for e in spec['edges']]
    if sorted(edges)!=sorted(geometry['edges']) or [i for i,n in enumerate(spec['nodes']) if n['blank']]!=geometry['blank_indices']:
        raise ValueError('PDF_FLOWCHART_PUBLIC_TOPOLOGY_CHANGED')
    scale=4;im=Image.new('RGB',(round(frame[0]*scale),round(frame[1]*scale)),'white');draw=ImageDraw.Draw(im)
    font_points=10.5;line_points=17.5
    for b,node in zip(geometry['nodes'],spec['nodes'],strict=True):
        x,y,w,h=(b[k]*scale for k in ('x','y','width','height'))
        draw.rounded_rectangle((x,y,x+w,y+h),radius=6*scale,outline='black',width=3)
        text='？' if node['blank'] else node['text'];font=_font(round(font_points*scale),text);_require_glyphs(font,text)
        lines=[];line=''
        for char in text:
            if char=='\n' or (line and draw.textlength(line+char,font=font)>w-8*scale):lines.append(line);line='' if char=='\n' else char
            else:line+=char
        if line:lines.append(line)
        if not lines or len(lines)*line_points*scale>h-8*scale:raise ValueError('PDF_FLOWCHART_NODE_TEXT_OVERFLOW')
        top=y+(h-len(lines)*line_points*scale)/2
        for i,line in enumerate(lines):
            bbox=draw.textbbox((0,0),line,font=font);width=bbox[2]-bbox[0];height=bbox[3]-bbox[1]
            if width>w-8*scale:raise ValueError('PDF_FLOWCHART_NODE_TEXT_OVERFLOW')
            draw.text((x+(w-width)/2-bbox[0],top+i*line_points*scale+(line_points*scale-height)/2-bbox[1]),line,font=font,fill='black')
    for b in geometry['arrows']:
        x,y,w,h=(b[k]*scale for k in ('x','y','width','height'))
        draw.polygon([(x,y+h*.3),(x+w*.6,y+h*.3),(x+w*.6,y),(x+w,y+h*.5),(x+w*.6,y+h),(x+w*.6,y+h*.7),(x,y+h*.7)],fill='black')
    out=BytesIO();im.save(out,'PNG')
    return out.getvalue(),{'kind':'source_frame_mind_map','node_count':len(spec['nodes']),'blank_indices':geometry['blank_indices'],
        'edges':geometry['edges'],'minimum_label_points':font_points,'public_content_preserved':True}
