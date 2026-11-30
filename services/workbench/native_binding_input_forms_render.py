"""Fresh system-only student field labels and blanks, preserving source aspect."""
from io import BytesIO
from PIL import Image, ImageDraw
from services.diagram_public_render import _font, _require_glyphs
from .native_binding_input_forms import FIELDS


def render_system_student_fields(proof):
    if (proof.get('validator') != 'native-system-student-fields.v1' or proof.get('schema_version') != 1
            or proof.get('selector') != 'context/student_fields' or proof.get('kind') != 'system_student_fields'):
        raise ValueError('SYSTEM_FORM_PROOF_INVALID')
    fields = proof.get('fields')
    width, height = proof.get('width_px'), proof.get('height_px')
    if (not isinstance(fields, list) or len(set(fields)) != len(fields) or not 2 <= len(fields) <= len(FIELDS)
            or any(field not in FIELDS for field in fields) or type(width) is not int or type(height) is not int
            or min(width, height) <= 0 or width * height > 40_000_000 or not width / height < .2):
        raise ValueError('SYSTEM_FORM_SHAPE_INVALID')
    from .native_binding_input_forms_geometry import validate_form_geometry
    layout=validate_form_geometry(proof)
    image=Image.new('RGB',(height,width),'white');draw=ImageDraw.Draw(image)
    max_height=min(row['label_ink_height_px'] for row in layout['rule_lines'])
    for field,row in zip(fields,layout['rule_lines'],strict=True):
        start,top,end,bottom=row['landscape_bbox_px']
        label=field+':'
        font=None
        for size in range(min(128,max_height+8),9,-1):
            trial=_font(size);bbox=draw.textbbox((0,0),label,font=trial)
            if bbox[3]-bbox[1]<=max_height and bbox[2]-bbox[0]<=start-row['label_rule_gap_px']:
                font=trial;break
        if font is None:raise ValueError('SYSTEM_FORM_LABEL_TOO_NARROW')
        _require_glyphs(font,label)
        bbox=draw.textbbox((0,0),label,font=font)
        draw.text((start-row['label_rule_gap_px']-bbox[2],top-1-bbox[3]),label,font=font,fill='black')
        draw.rectangle((start,top,end-1,bottom-1),fill='black')
    image=image.transpose(Image.Transpose.ROTATE_90)
    output=BytesIO();image.save(output,'PNG');return output.getvalue()
