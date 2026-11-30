"""Validated CJK font aliases retain isolated renderer paths and explicit scope."""
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
from xml.etree import ElementTree as ET

from services.template_documents.source_fonts import font_environment


class SourceFontEnvironmentTests(unittest.TestCase):
    def test_verified_hei_and_generic_families_keep_distinct_preferred_fonts(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            result = font_environment(root)
            config = ET.parse(result['FONTCONFIG_FILE']).getroot()
            aliases = {a.findtext('family'): [f.text for f in a.findall('accept/family')]
                       for a in config.findall('alias')}
            self.assertIn('Songti SC', aliases['宋体'])
            self.assertIn('Kaiti SC', aliases['楷体_GB2312'])
            self.assertIn('Heiti SC', aliases['黑体'])
            self.assertFalse(config.findall('alias/prefer'), 'Original faces must win')
            self.assertFalse(config.findall('match'), 'No universal unknown-font override')

    def test_config_and_writable_cache_remain_inside_converter_directory(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            result = font_environment(root)
            self.assertEqual(result['FONTCONFIG_PATH'], str(root))
            self.assertEqual(Path(result['FONTCONFIG_FILE']).parent, root)
            cache = Path(result['XDG_CACHE_HOME'])
            self.assertEqual(cache.parent, root)
            self.assertTrue(cache.is_dir())
            config = ET.parse(result['FONTCONFIG_FILE']).getroot()
            self.assertEqual(config.findtext('cachedir'), str(cache))
            self.assertNotIn('include', [node.tag for node in config])

    def test_trusted_font_directory_xml_is_escaped_and_not_a_new_cache_scope(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            fonts = root / 'trusted & <fonts>'
            fonts.mkdir()
            (fonts/'example.ttf').write_bytes(b'test-font')
            with patch.dict('os.environ', {'ZHIJUAN_DOCUMENT_FONT_DIR': str(fonts)}):
                result = font_environment(root)
            config = ET.parse(result['FONTCONFIG_FILE']).getroot()
            self.assertIn(str(root/'configured-fonts'), [node.text for node in config.findall('dir')])
            self.assertEqual((root/'configured-fonts/0.ttf').read_bytes(),b'test-font')
            self.assertNotIn(str(fonts.resolve()),[node.text for node in config.findall('dir')])
            self.assertEqual(config.findtext('cachedir'), str(root/'font-cache'))

    def test_missing_font_directories_fail_without_silent_empty_render(self):
        with tempfile.TemporaryDirectory() as directory:
            with patch.object(Path, 'is_dir', return_value=False):
                with self.assertRaisesRegex(RuntimeError, '未找到字体目录'):
                    font_environment(Path(directory))

    def test_user_fonts_are_staged_without_exposing_home(self):
        with tempfile.TemporaryDirectory() as directory:
            home = Path(directory) / 'home'
            fonts = home / 'Library/Fonts'
            fonts.mkdir(parents=True)
            (fonts / 'installed.ttf').write_bytes(b'font')
            (fonts / 'private.txt').write_text('not a font')
            root = Path(directory) / 'render'
            root.mkdir()
            with patch.object(Path, 'home', return_value=home):
                config = ET.parse(font_environment(root)['FONTCONFIG_FILE']).getroot()
            self.assertNotIn(str(fonts), [n.text for n in config.findall('dir')])
            self.assertEqual([p.suffix for p in (root / 'user-fonts').iterdir()], ['.ttf'])


if __name__ == '__main__':
    unittest.main()
