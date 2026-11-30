"""Bounded mapping checks; missing native data must never be filled from source."""
import unittest

from tools.reference_layout_integration.library_probe_contract import map_items


def source(texts):
    return {'source_sha256': 'fixture-only', 'segments': [
        {'source_id': f's{i}', 'text': t} for i,t in enumerate(texts)], 'images': [], 'tables': []}


def observed(items):
    return {'engine':'fixture', 'version':'0', 'items':items}


class MappingLimits(unittest.TestCase):
    def test_duplicate_text_never_guesses_original_paragraph_id(self):
        mapped=map_items(source(['重复','重复']), observed([{'native_id':'n1','kind':'text','text':'重复'}]))
        self.assertEqual(mapped['mapping'][0]['source_ids'], [])
        self.assertEqual(mapped['mapping'][0]['candidate_count'], 2)
        self.assertEqual(mapped['status'], 'REVIEW')

    def test_source_picture_cannot_hide_missing_native_picture(self):
        original=source(['正文'])
        original['images']=[{'source_id':'image0','pixel_sha256':'old'}]
        mapped=map_items(original, observed([{'native_id':'n1','kind':'text','text':'正文'}]))
        self.assertEqual(mapped['source_images_without_pixel_match'], ['image0'])
        self.assertEqual(mapped['native_counts']['images'], 0)

    def test_text_coverage_does_not_fabricate_physical_page(self):
        mapped=map_items(source(['正文']), observed([{'native_id':'n1','kind':'text','text':'正文'}]))
        self.assertIsNone(mapped['mapping'][0]['page'])
        self.assertIsNone(mapped['mapping'][0]['bbox'])
        self.assertNotIn('complete', mapped)


if __name__=='__main__':
    unittest.main()
