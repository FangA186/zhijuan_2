"""Prove a narrow rotated form by long rules and pre-rule label ink, not aspect alone."""
from io import BytesIO
import hashlib
from PIL import Image
from services.reference_layout.native_manifest import digest


def rotated_form_geometry(raw, field_count):
    with Image.open(BytesIO(raw)) as opened:
        image=opened.convert('RGBA')
    white=Image.new('RGBA',image.size,'white');white.alpha_composite(image)
    gray=white.convert('L');width,height=gray.size
    minimum=max((3*width+1)//2,height//(field_count*6))
    columns=[]
    for x in range(width):
        runs=[];start=None
        for y in range(height+1):
            ink=y<height and gray.getpixel((x,y))<128
            if ink and start is None:start=y
            if not ink and start is not None:
                if y-start>=minimum:runs.append((start,y-1))
                start=None
        if runs:columns.append((x,runs))
    if (not columns or len(columns)>max(3,width//20)
            or [x for x,_ in columns]!=list(range(columns[0][0],columns[-1][0]+1))
            or len(columns[0][1])!=field_count
            or any(runs!=columns[0][1] for _,runs in columns)):
        raise ValueError('SYSTEM_FORM_RULE_LINES_UNSUPPORTED')
    left,right=columns[0][0],columns[-1][0]
    if not width//2<left<width-3:raise ValueError('SYSTEM_FORM_ORIENTATION_UNSUPPORTED')
    landscape=gray.transpose(Image.Transpose.ROTATE_270)
    lines=[];previous=0
    for top,bottom in reversed(columns[0][1]):
        start,end=height-1-bottom,height-1-top
        if start<=previous:raise ValueError('SYSTEM_FORM_LABEL_SPACING_UNSUPPORTED')
        ink=landscape.crop((previous,0,start,width)).point(lambda value:255 if value<128 else 0)
        bbox=ink.getbbox()
        if bbox is None:raise ValueError('SYSTEM_FORM_LABEL_INK_MISSING')
        x0,y0,x1,y1=bbox;x0+=previous;x1+=previous
        gap=start-x1;label_height=y1-y0
        if (y1>left or not width//5<=label_height<width*4//5
                or not 1<=gap<=width//2):
            raise ValueError('SYSTEM_FORM_ORIENTATION_UNSUPPORTED')
        lines.append({'portrait_bbox_px':[left,top,right+1,bottom+1],
            'landscape_bbox_px':[start,left,end+1,right+1],
            'label_rule_gap_px':gap,'label_ink_height_px':label_height})
        previous=end+1
    proof={'layout_version':1,'orientation':'rotated_ccw90','field_order':'bottom_to_top',
        'rule_axis':'vertical','image_sha256':hashlib.sha256(raw).hexdigest(),'ink_threshold_8bit':128,'minimum_rule_length_px':minimum,
        'portrait_size_px':[width,height],'landscape_size_px':[height,width],'rule_lines':lines}
    return {**proof,'geometry_digest':digest(proof)}


def validate_form_geometry(proof):
    geometry=proof.get('layout')
    if not isinstance(geometry,dict):raise ValueError('SYSTEM_FORM_LAYOUT_PROOF_REQUIRED')
    raw={k:v for k,v in geometry.items() if k!='geometry_digest'}
    if geometry.get('geometry_digest')!=digest(raw) or geometry.get('orientation')!='rotated_ccw90':
        raise ValueError('SYSTEM_FORM_LAYOUT_PROOF_CHANGED')
    if geometry.get('image_sha256')!=proof.get('image_sha256'):raise ValueError('SYSTEM_FORM_LAYOUT_IMAGE_CHANGED')
    if geometry.get('portrait_size_px')!=[proof['width_px'],proof['height_px']]:
        raise ValueError('SYSTEM_FORM_LAYOUT_PROOF_CHANGED')
    if len(geometry.get('rule_lines',[]))!=len(proof['fields']):raise ValueError('SYSTEM_FORM_LAYOUT_FIELD_COUNT_CHANGED')
    return geometry
