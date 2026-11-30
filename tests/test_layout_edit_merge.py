from unittest import TestCase
from services.draft_first.layout_edit_contract import merge_edits


def edit(**values):
    return {'target':'node','id':'q','format':values}


class EditMerge(TestCase):
    def test_later_spacing_fix_keeps_previous_font_and_option_layout(self):
        result=merge_edits([edit(font_size_pt=11,option_layout='horizontal')], [edit(space_after_pt=3)])
        self.assertEqual(result,[edit(font_size_pt=11,option_layout='horizontal',space_after_pt=3)])

    def test_same_batch_conflicting_values_stop_but_disjoint_values_merge(self):
        with self.assertRaises(ValueError): merge_edits([edit(font_size_pt=11)],[edit(font_size_pt=10)],replace=False)
        self.assertEqual(merge_edits([edit(font_size_pt=11)],[edit(space_after_pt=3)],replace=False),
                         [edit(font_size_pt=11,space_after_pt=3)])
