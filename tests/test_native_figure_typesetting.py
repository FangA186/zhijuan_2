"""Actual PNG presentation inside frozen frames, with no clipped or shrunk labels."""
from io import BytesIO
import unittest
from PIL import Image
from services.scientific_diagrams_render import render_scientific
from services.reference_layout.native_graphic_renderer import native_scientific_png, transparent
from services.reference_layout.native_selectors import render_selector, selector_atoms
from services.exam.student_native_readability import display_facts


def formula(text='CO₂ + H₂O → H₂CO₃'):
    return {'kind':'scientific','family':'chemical_expression','width':935,'height':282,'panel_count':1,
        'elements':[{'type':'text','panel':0,'x':90,'y':130,'size':28,'text':text}]}


class NativeFigureTypesettingTests(unittest.TestCase):
    def test_transparency_preserves_every_pixel_over_white(self):
        raw,_=render_scientific(formula()); source=Image.open(BytesIO(raw)).convert('RGBA')
        result=transparent(raw)
        self.assertEqual(Image.alpha_composite(Image.new('RGBA',source.size,'white'),result).tobytes(),source.tobytes())
        self.assertEqual(result.getpixel((0,0))[3],0)

    def test_small_formula_keeps_canvas_and_is_typeset_at_readable_physical_size(self):
        spec=formula();raw,_=render_scientific(spec)
        result, report=native_scientific_png(raw,spec,(47.2,14.2))
        self.assertEqual(Image.open(BytesIO(result)).size,(935,282))
        self.assertGreaterEqual(report['minimum_label_points'],6)
        self.assertEqual(report['label_count'],1)
        self.assertEqual(report['label_overlap_check'],'PASS')
        self.assertEqual(spec,formula())

    def test_unfit_text_fails_instead_of_being_truncated_or_shrunk(self):
        spec=formula('NaHCO₃CaCO₃Na₂CO₃CO₂H₂O');raw,_=render_scientific(spec)
        with self.assertRaisesRegex(ValueError,'NATIVE_GRAPHIC_TEXT_CAPACITY'):
            native_scientific_png(raw,spec,(9,11.25))

    def test_source_option_label_after_an_image_is_retained_without_old_body(self):
        selector='q9/option/C/1'
        self.assertEqual(render_selector('C．旧私有题面',selector,lambda *a:'新公开题面'),'C．新公开题面')
        self.assertEqual(render_selector('C．旧私有题面',selector,lambda *a:'C．新公开题面'),'C．新公开题面')
        with self.assertRaises(ValueError): selector_atoms(['q9/option/A/1','q9/option/B/1'])
        with self.assertRaises(ValueError): render_selector('c．old',selector,lambda *a:'new')

    def test_student_profile_uses_high_while_parser_remains_xhigh(self):
        from tools.live_budget_responses import prepare_request,configured_model
        for role,effort in (('student_author','high'),('template_parser','xhigh')):
            instructions=f'Role: {role}.\nRun-Ref: t1'
            request={'model':configured_model(),'instructions':instructions,'input':'{}'}
            self.assertEqual(prepare_request(request)['reasoning']['effort'],effort)

    def test_only_bounded_format_facts_cross_author_allowlist(self):
        value={'type':'asset','diagram_shape':{'family':'particle_model'},'native_display_frame_points':[19.5,18.75],
            'minimum_label_points':0,'private_source_text':'SECRET'}
        clean=display_facts(value)
        self.assertEqual(clean['minimum_label_points'],6)
        self.assertTrue(clean['prefer_unlabelled_shapes'])
        self.assertNotIn('SECRET',str(clean))
        with self.assertRaises(ValueError): display_facts({**value,'native_display_frame_points':[True,10]})


if __name__=='__main__':unittest.main()


def test_point_below_drawing_is_not_relocated_as_a_centered_caption():
    spec={'kind':'scientific','family':'illustration','width':585,'height':450,'panel_count':1,
        'elements':[{'type':'line','panel':0,'points':[[55,250],[525,250]]},
                    {'type':'line','panel':0,'points':[[150,200],[150,300]]},
                    {'type':'line','panel':0,'points':[[150,300],[300,150]]},
                    {'type':'text','panel':0,'x':126,'y':313,'size':16,'text':'A′'}]}
    raw,_=render_scientific(spec);output,report=native_scientific_png(raw,spec,(100,77))
    image=Image.open(BytesIO(output));assert image.getchannel('A').getbbox()[3]<400
    assert report['minimum_label_points']>=6
    spec['elements'][-1]['text']='图1';raw,_=render_scientific(spec)
    output,_=native_scientific_png(raw,spec,(100,77))
    assert Image.open(BytesIO(output)).getchannel('A').getbbox()[3]>400
