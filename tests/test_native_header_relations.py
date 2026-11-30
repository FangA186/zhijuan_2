"""Header rebuilding drops stale relations instead of refusing a usable header."""
import unittest

from lxml import etree

from services.reference_layout.native_headers import rebuild_header

NS = ('xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main" '
      'xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships" '
      'xmlns:v="urn:schemas-microsoft-com:vml"')


def header(inner):
    return etree.fromstring(f'<w:hdr {NS}>{inner}</w:hdr>')


class HeaderRebuildTests(unittest.TestCase):
    def test_stale_relationship_is_dropped_not_fatal(self):
        root = header(
            '<w:p><w:r><w:pict><v:rect style="width:100pt;height:20pt"/></w:pict></w:r>'
            '<w:hyperlink r:id="rId5"><w:r><w:t>旧链接</w:t></w:r></w:hyperlink></w:p>')
        output = rebuild_header(root)
        text = etree.tostring(output, encoding="unicode")
        self.assertNotIn("rId5", text)
        self.assertNotIn("旧链接", text)
        self.assertIn("v:rect", text)

    def test_header_without_relations_still_rebuilds(self):
        root = header('<w:p><w:r><w:pict><v:rect style="width:200pt;height:30pt"/></w:pict></w:r></w:p>')
        output = rebuild_header(root)
        self.assertEqual(output.tag.split('}')[-1], 'hdr')

    def test_unsupported_field_still_fails_closed(self):
        root = header('<w:p><w:r><w:instrText>INCLUDETEXT</w:instrText></w:r></w:p>')
        with self.assertRaises(ValueError):
            rebuild_header(root)

    def test_unsafe_style_value_still_fails(self):
        root = header('<w:p><w:r><w:pict><v:rect style="left:expression(1);width:10pt"/></w:pict></w:r></w:p>')
        with self.assertRaisesRegex(ValueError, 'HEADER_STYLE'):
            rebuild_header(root)


if __name__ == '__main__':
    unittest.main()
