"""Static textbox XML allowlist; no relationships, binary caches, fields or objects."""
import re
from .native_model import NS, W, q

V = 'urn:schemas-microsoft-com:vml'
WP = 'http://schemas.openxmlformats.org/drawingml/2006/wordprocessingDrawing'
WPS = 'http://schemas.microsoft.com/office/word/2010/wordprocessingShape'
MC = 'http://schemas.openxmlformats.org/markup-compatibility/2006'
O = 'urn:schemas-microsoft-com:office:office'
W10 = 'urn:schemas-microsoft-com:office:word'
A = NS['a']
# Geometry is retained, never evaluated as arbitrary CSS or URI content.
ATTRS = {
 MC: {'AlternateContent': set(), 'Choice': {'Requires'}, 'Fallback': set()},
 V: {'shapetype': {'id','coordsize','spt','path'}, 'stroke': {'joinstyle'},
     'path': {'gradientshapeok','connecttype'}, 'shape': {'id','spid','type','style','fillcolor','stroked','strokeweight'},
     'textbox': {'inset'}},
 W10: {'wrap': {'anchorx','anchory','type'}},
 WP: {'anchor': {'distT','distB','distL','distR','simplePos','relativeHeight','behindDoc','locked','layoutInCell','allowOverlap'},
      'simplePos': {'x','y'}, 'positionH': {'relativeFrom'}, 'positionV': {'relativeFrom'}, 'posOffset': set(),
      'extent': {'cx','cy'}, 'effectExtent': {'l','t','r','b'}, 'wrapNone': set(), 'docPr': {'id','name'},
      'cNvGraphicFramePr': set()},
 WPS: {'wsp': set(), 'cNvSpPr': {'txBox'}, 'spPr': {'bwMode'}, 'txbx': set(),
       'bodyPr': {'rot','spcFirstLastPara','vertOverflow','horzOverflow','vert','wrap','lIns','tIns','rIns','bIns',
                  'numCol','spcCol','rtlCol','fromWordArt','anchor','anchorCtr','forceAA','compatLnSpc','upright'},
       'style': set()},
 A: {'graphic': set(), 'graphicData': {'uri'}, 'graphicFrameLocks': set(), 'spLocks': {'noChangeArrowheads'},
     'xfrm': set(), 'off': {'x','y'}, 'ext': {'cx','cy'}, 'prstGeom': {'prst'}, 'avLst': set(),
     'solidFill': set(), 'srgbClr': {'val'}, 'schemeClr': {'val'}, 'ln': {'w'}, 'noFill': set(),
     'miter': {'lim'}, 'effectLst': set(), 'lnRef': {'idx'}, 'fillRef': {'idx'}, 'effectRef': {'idx'},
     'fontRef': {'idx'}, 'noAutofit': set()},
 W: {'drawing': set(), 'pict': set(), 'txbxContent': set(), 'p': set(), 'r': set(), 't': {'space'},
     'pPr': set(), 'rPr': set(), 'rFonts': {'ascii','hAnsi','eastAsia','cs','hint'},
     'sz': {'val'}, 'szCs': {'val'}, 'b': {'val'}, 'bCs': {'val'}, 'i': {'val'}, 'iCs': {'val'},
     'jc': {'val'}, 'spacing': {'before','after','line','lineRule'}, 'ind': {'left','right','firstLine','hanging'},
     'color': {'val'}, 'lang': {'val','eastAsia','bidi'}, 'u': {'val'}, 'keepNext': {'val'}, 'keepLines': {'val'}}}


def static_tree(node):
    from lxml import etree as ET
    for item in node.iter():
        name = ET.QName(item)
        allowed = ATTRS.get(name.namespace, {}).get(name.localname)
        if allowed is None: raise ValueError('NATIVE_TEXTBOX_XML_UNSUPPORTED')
        for key, value in item.attrib.items():
            attr = ET.QName(key)
            if name.namespace == W and attr.namespace == W and attr.localname.startswith('rsid'):
                continue
            if (attr.localname not in allowed or attr.namespace not in {None, W, O,
                    'http://www.w3.org/XML/1998/namespace'}):
                raise ValueError('NATIVE_TEXTBOX_ATTRIBUTE_UNSUPPORTED')
            if (len(value) > 1400 or any(ord(c) < 32 for c in value)
                    or any(token in value.lower() for token in ('url(', 'javascript:', 'data:', 'file:', 'https:'))):
                raise ValueError('NATIVE_TEXTBOX_ATTRIBUTE_UNSAFE')
        if name.namespace == W and name.localname == 'p' and any(c.tag not in {q('pPr'),q('r')} for c in item):
            raise ValueError('NATIVE_TEXTBOX_PARAGRAPH_UNSUPPORTED')
        if name.namespace == W and name.localname == 'r' and any(c.tag not in {q('rPr'),q('t')} for c in item):
            raise ValueError('NATIVE_TEXTBOX_RUN_UNSUPPORTED')
        if name.namespace == W and name.localname == 't' and item.getparent().tag != q('r'):
            raise ValueError('NATIVE_TEXTBOX_RUN_UNSUPPORTED')
        if name.namespace in {WP, A, WPS}:
            numeric = {'cx','cy','x','y','l','t','r','b','w','lim','lIns','tIns','rIns','bIns',
                       'distT','distB','distL','distR','spcCol'}
            for attr, value in item.attrib.items():
                if attr in numeric and (not re.fullmatch(r'\d{1,10}', value) or int(value) > 25_400_000):
                    raise ValueError('NATIVE_TEXTBOX_MEASURE_UNSUPPORTED')
        if name.namespace == V and name.localname == 'shape' and item.get('{'+O+'}spid') is not None:
            if not re.fullmatch(r'_x0000_s[0-9]{1,10}', item.get('{'+O+'}spid')):
                raise ValueError('NATIVE_TEXTBOX_IDENTIFIER_UNSUPPORTED')
        if name.localname == 'graphicData' and item.get('uri') != WPS:
            raise ValueError('NATIVE_TEXTBOX_GRAPHIC_UNSUPPORTED')
        if name.localname == 'Choice' and item.get('Requires') != 'wps':
            raise ValueError('NATIVE_TEXTBOX_CHOICE_UNSUPPORTED')
        if name.localname == 'prstGeom' and item.get('prst') != 'rect':
            raise ValueError('NATIVE_TEXTBOX_GEOMETRY_UNSUPPORTED')
        if name.localname == 'shapetype' and (item.get('id') != '_x0000_t202' or item.get('path') != 'm,l,21600r21600,l21600,xe'
                or item.get('coordsize') != '21600,21600' or item.get('{'+O+'}spt') != '202'):
            raise ValueError('NATIVE_TEXTBOX_SHAPETYPE_UNSUPPORTED')
        if name.namespace == WPS and name.localname == 'bodyPr' and (
                item.get('rot', '0') != '0' or item.get('vert', 'horz') != 'horz'
                or item.get('numCol', '1') != '1'):
            raise ValueError('NATIVE_TEXTBOX_ROTATED_OR_COLUMNS')
        if item.tail and item.tail.strip():
            raise ValueError('NATIVE_TEXTBOX_HIDDEN_TEXT_UNSUPPORTED')
        if item.text and name.localname not in {'t','posOffset'} and item.text.strip():
            raise ValueError('NATIVE_TEXTBOX_HIDDEN_TEXT_UNSUPPORTED')


def content_signature(paragraph):
    from lxml import etree as ET
    return [(n.tag, sorted((k,v) for k,v in n.attrib.items() if not ET.QName(k).localname.startswith('rsid')),
             n.text or '') for n in paragraph.iter()]
