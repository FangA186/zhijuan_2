"""Keep mathematical circle symbols out of the CJK fallback shaping span."""
from copy import deepcopy
import re
from lxml import etree as ET
from .native_model import NS,q


def append_shaped_runs(parent, position, properties, text, append_text):
    # LibreOffice/PingFang fallback for U+2299 can overlap and lose adjacent CJK
    # glyphs. A separate explicit symbol font retains content, size and spacing.
    for segment in re.split('(⊙)', text):
        if not segment:
            continue
        run = ET.Element(q('r')); props = deepcopy(properties)
        if segment == '⊙':
            fonts = props.find('w:rFonts', NS)
            if fonts is not None:
                props.remove(fonts)
            fonts = ET.SubElement(props,q('rFonts'))
            for kind in ('ascii','hAnsi','eastAsia','cs'):
                fonts.set(q(kind),'Arial')
        run.append(props);append_text(run,segment)
        parent.insert(position,run);position+=1
    return position
