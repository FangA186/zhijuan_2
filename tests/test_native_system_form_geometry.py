"""Orientation must be proven by exact rules and label-side geometry."""
from copy import deepcopy
from io import BytesIO
from unittest import TestCase
from PIL import Image
from services.workbench.native_binding_input_forms_geometry import rotated_form_geometry
from services.workbench.native_binding_input_forms_render import render_system_student_fields
from tests.native_system_form_fixture import form_png
from tests import test_native_binding_input_forms as form_tests
from services.workbench.native_binding_input_forms import system_form_images


class SystemFormGeometryTests(TestCase):
    def test_real_rotated_rules_match_field_count_and_fresh_rule_pixels(self):
        raw=form_png();geometry=rotated_form_geometry(raw,3)
        self.assertEqual(geometry['orientation'],'rotated_ccw90')
        self.assertEqual(len(geometry['rule_lines']),3)
        source,bundle=form_tests.SystemFormTests().fixture();proof=system_form_images(source,bundle)[0]
        fresh=Image.open(BytesIO(render_system_student_fields(proof)))
        self.assertEqual(fresh.size,(80,1000))
        for rule in proof['layout']['rule_lines']:
            x0,y0,x1,y1=rule['portrait_bbox_px']
            self.assertTrue(all(fresh.getpixel((x,y))==(0,0,0) for x in range(x0,x1) for y in range(y0,y1)))
        self.assertEqual(proof['layout']['field_order'],'bottom_to_top')

    def test_missing_extra_count_ambiguous_lines_and_wrong_orientation_reject(self):
        for raw,count in [(form_png(missing=True),3),(form_png(),4),
                          (form_png(ambiguous=True),3),(form_png(clockwise=True),3)]:
            with self.assertRaises(ValueError):rotated_form_geometry(raw,count)
        blank=BytesIO();Image.new('RGB',(80,1000),'white').save(blank,'PNG')
        with self.assertRaises(ValueError):rotated_form_geometry(blank.getvalue(),3)

    def test_layout_digest_and_source_image_identity_are_not_reusable_assertions(self):
        source,bundle=form_tests.SystemFormTests().fixture();proof=system_form_images(source,bundle)[0]
        bad=deepcopy(proof);bad['layout']['rule_lines'][0]['landscape_bbox_px'][0]+=1
        with self.assertRaisesRegex(ValueError,'PROOF_CHANGED'):render_system_student_fields(bad)
        bad=deepcopy(proof);bad['image_sha256']='0'*64
        with self.assertRaisesRegex(ValueError,'IMAGE_CHANGED'):render_system_student_fields(bad)
        bad=deepcopy(proof);del bad['layout']
        with self.assertRaisesRegex(ValueError,'PROOF_REQUIRED'):render_system_student_fields(bad)
