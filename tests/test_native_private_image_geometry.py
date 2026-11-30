"""Displayed view geometry is occurrence-specific; original pixels are never cropped."""
from io import BytesIO
from zipfile import ZipFile
import copy
import unittest
from docx import Document
from docx.shared import Inches
from PIL import Image
from lxml import etree as ET
from services.reference_layout.native_model import own_nodes, R, A
from services.reference_layout.native_manifest import source_tree
from services.workbench.native_private_image_geometry import attach_private_image_geometry, validate_display_shapes


def fixture():
    picture = BytesIO(); Image.new('RGB', (200, 100), 'white').save(picture, 'PNG')
    document = Document()
    for width in (1, 2):
        picture.seek(0); document.add_picture(picture, width=Inches(width), height=Inches(1))
    out = BytesIO(); document.save(out)
    with ZipFile(BytesIO(out.getvalue())) as package:
        entries = {n: package.read(n) for n in package.namelist()}
    root = ET.fromstring(entries['word/document.xml'])
    fills = root.findall('.//{http://schemas.openxmlformats.org/drawingml/2006/picture}blipFill')
    for fill, values in zip(fills, [{'r': '41570'}, {'l': '59755', 'r': '-426'}]):
        crop = ET.Element('{' + A + '}srcRect', **values); fill.insert(1, crop)
    entries['word/document.xml'] = ET.tostring(root)
    output = BytesIO()
    with ZipFile(output, 'w') as package:
        for name, data in entries.items(): package.writestr(name, data)
    source = output.getvalue()
    rows, bindings = [], []
    for index, (pid, node) in enumerate(source_tree(source)[1].items()):
        blips = own_nodes(node, './/a:blip')
        if not blips: continue
        rid = blips[0].get('{' + R + '}embed')
        rows.append({'paragraph_id': pid, 'private_images': [{'image_ordinal': 1, 'relationship_id': rid}]})
        bindings.append({'paragraph_id': pid, 'images': {rid: 'q' + str(index+1) + '/prompt/0'}})
    return source, {'paragraphs': rows}, bindings, entries


class PrivateImageGeometryTests(unittest.TestCase):
    def test_same_image_has_two_crop_views_with_frame_not_intrinsic_ratio(self):
        source, inventory, _, _ = fixture()
        before = bytes(source)
        result = attach_private_image_geometry(inventory, source)
        images = [p['private_images'][0] for p in result['paragraphs']]
        self.assertEqual(images[0]['relationship_id'], images[1]['relationship_id'])
        self.assertEqual(images[0]['source_crop'], {'l': 0, 't': 0, 'r': 41570, 'b': 0})
        self.assertEqual(images[1]['source_crop']['r'], -426)
        self.assertEqual([i['display_aspect_ratio'] for i in images], [1.0, 2.0])
        self.assertEqual(source, before)

    def test_scientific_shape_must_match_each_exact_occurrence_frame(self):
        source, _, bindings, _ = fixture()
        semantics = {next(iter(e['images'].values())): {'diagram_kind': 'scientific',
            'diagram_shape': {'aspect_ratio': ratio}} for e, ratio in zip(bindings, (1.0, 2.0))}
        validate_display_shapes(source, bindings, semantics)
        first = next(iter(bindings[0]['images'].values()))
        semantics[first]['diagram_shape']['aspect_ratio'] = 2.0
        with self.assertRaisesRegex(ValueError, 'DISPLAY_RATIO_CHANGED'):
            validate_display_shapes(source, bindings, semantics)
        validate_display_shapes(source, bindings, {})  # System-only form images are separate proof path.

    def test_bad_crop_or_ambiguous_extent_never_gets_guessed(self):
        source, inventory, _, entries = fixture()
        for change in ('crop', 'extent'):
            values = dict(entries)
            root = ET.fromstring(values['word/document.xml'])
            if change == 'crop': root.find('.//{' + A + '}srcRect').set('l', '100000')
            else:
                frame = root.find('.//{http://schemas.openxmlformats.org/drawingml/2006/wordprocessingDrawing}inline')
                extent = frame.find('{http://schemas.openxmlformats.org/drawingml/2006/wordprocessingDrawing}extent')
                frame.append(copy.deepcopy(extent))
            values['word/document.xml'] = ET.tostring(root)
            output = BytesIO()
            with ZipFile(output, 'w') as package:
                for name, data in values.items(): package.writestr(name, data)
            with self.assertRaises(ValueError):
                attach_private_image_geometry(copy.deepcopy(inventory), output.getvalue())
