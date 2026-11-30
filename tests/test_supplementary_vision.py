"""Supplementary images travel as vision blocks; they are context, not quotable text sources."""
import base64
import hashlib
import unittest
from unittest.mock import patch

from services.requirements import vision
from services.requirements.sources import collect_sources

PNG = base64.b64decode(
    "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mP8z8BQDwAEhQGAhKmMIQAAAABJRU5ErkJggg==")
SHA = hashlib.sha256(PNG).hexdigest()


def session(count=1, media="image/png"):
    return {"session_id": "s", "state": {}, "messages": [], "files": [
        {"id": f"a{i}", "kind": "original", "source_purpose": "supplementary", "status": "READY",
         "media_type": media, "template_id": "t1", "name": f"图{i}.png"} for i in range(count)]}


def bundle(count=1):
    groups = [{"source_purpose": "supplementary", "asset_id": f"a{i}", "complete": True, "errors": [],
               "assets": [{"asset_id": f"a{i}", "role": "original", "source_purpose": "supplementary",
                           "media_type": "image/png", "sha256": SHA, "storage_key": f"t1/a{i}.png"}],
               "segments": []} for i in range(count)]
    return {"supplementary": {"schema_version": 1, "groups": groups}}


class Store:
    def read(self, key): return PNG


class VisionManifestTests(unittest.TestCase):
    def test_manifest_uses_bundle_asset_identity(self):
        with patch.object(vision.TemplateDocumentRepository, "get_source_bundle", return_value=bundle()):
            rows = vision.manifest(session())
        self.assertEqual(rows, [{"asset_id": "a0", "sha256": SHA, "media_type": "image/png",
                                 "storage_key": "t1/a0.png"}])

    def test_payload_matches_dsh_block_contract(self):
        rows = [{"asset_id": "a0", "sha256": SHA, "media_type": "image/png", "storage_key": "t1/a0.png"}]
        payloads = vision.payloads(rows, store=Store())
        self.assertEqual(len(payloads), 1)
        self.assertEqual(set(payloads[0]),
                         {"paragraph_id", "relationship_id", "sha256", "media_type", "data_base64"})
        self.assertEqual(base64.b64decode(payloads[0]["data_base64"]), PNG)
        self.assertEqual(payloads[0]["media_type"], "image/png")

    def test_more_than_twelve_images_rejected(self):
        with patch.object(vision.TemplateDocumentRepository, "get_source_bundle", return_value=bundle(13)):
            with self.assertRaises(ValueError) as caught:
                vision.manifest(session(13))
        self.assertIn("12", str(caught.exception))

    def test_incomplete_group_rejected(self):
        broken = bundle()
        broken["supplementary"]["groups"][0]["complete"] = False
        with patch.object(vision.TemplateDocumentRepository, "get_source_bundle", return_value=broken):
            with self.assertRaises(ValueError) as caught:
                vision.manifest(session())
        self.assertIn("完整保存", str(caught.exception))

    def test_oversized_total_rejected(self):
        rows = [{"asset_id": f"a{i}", "sha256": SHA, "media_type": "image/png", "storage_key": f"k{i}"}
                for i in range(2)]
        big = b"x" * (vision.MAX_BYTES // 2 + 1)

        class BigStore:
            def read(self, key): return big

        with self.assertRaises(ValueError) as caught:
            vision.payloads(rows, store=BigStore())
        self.assertIn("6MB", str(caught.exception))


class VisionLimitConfigTests(unittest.TestCase):
    def test_limits_come_from_settings_and_env(self):
        import os
        from unittest.mock import patch as env_patch
        from services.api.settings import Settings
        with env_patch.dict(os.environ, {"ZHIJUAN_VISION_MAX_IMAGES": "3", "ZHIJUAN_VISION_MAX_BYTES": "1234"}):
            configured = Settings()
        self.assertEqual((configured.vision_max_images, configured.vision_max_bytes), (3, 1234))
        self.assertEqual(vision.MAX_IMAGES, Settings().vision_max_images)


class TextSourceTests(unittest.TestCase):
    def test_image_without_override_is_not_a_text_source(self):
        sources = collect_sources(session(), {"taught_scope": {"topics": ["第一单元"]}},
                                  bundle_loader=lambda _tid: bundle(), file_store=Store())
        self.assertEqual([row["id"] for row in sources], ["scope:0"])

    def test_image_with_override_still_becomes_text(self):
        session_data = {**session(), "state": {"material_text_overrides": {"a0": "图片要求：第一单元"}}}
        sources = collect_sources(session_data, {"taught_scope": {"topics": ["第一单元"]}},
                                  bundle_loader=lambda _tid: bundle(), file_store=Store())
        self.assertEqual([row["id"] for row in sources], ["scope:0", "file:a0:0"])




DOCX = "application/vnd.openxmlformats-officedocument.wordprocessingml.document"


def docx_with_picture():
    import io as _io
    from docx import Document
    from docx.shared import Inches
    from PIL import Image as _Image
    doc = Document(); doc.add_paragraph("要求：考查范围1-8课。")
    image = _io.BytesIO(); _Image.new("RGB", (100, 50), "white").save(image, format="PNG"); image.seek(0)
    doc.add_picture(image, width=Inches(1))
    out = _io.BytesIO(); doc.save(out)
    return out.getvalue()


def docx_session(picture: bool):
    return {"session_id": "s", "state": {}, "messages": [],
            "files": [{"id": "d1", "kind": "original", "source_purpose": "supplementary",
                       "status": "READY", "media_type": DOCX, "template_id": "t1", "name": "要求.docx"}]}


def docx_bundle(picture: bool, previews: bool):
    assets = [{"asset_id": "d1", "role": "original", "source_purpose": "supplementary",
               "media_type": DOCX, "sha256": "d" * 64, "storage_key": "t1/d1.docx"}]
    if previews:
        assets.append({"asset_id": "p1", "role": "page_preview", "media_type": "image/png",
                       "sha256": "f" * 64, "storage_key": "t1/p1.png"})
    return {"supplementary": {"schema_version": 1, "groups": [
        {"source_purpose": "supplementary", "asset_id": "d1", "complete": True, "errors": [],
         "assets": assets, "segments": []}]}}


class DocxVisionTests(unittest.TestCase):
    def test_word_with_pictures_sends_rendered_pages_as_vision(self):
        with patch.object(vision.TemplateDocumentRepository, "get_source_bundle", return_value=docx_bundle(True, True)), \
             patch.object(vision.TemplateFileStore, "read", return_value=docx_with_picture()):
            rows = vision.manifest(docx_session(True))
        self.assertEqual([r["asset_id"] for r in rows], ["p1"])

    def test_word_without_pictures_sends_nothing_to_vision(self):
        plain = __import__("io").BytesIO()
        from docx import Document
        doc = Document(); doc.add_paragraph("纯文字要求"); doc.save(plain)
        with patch.object(vision.TemplateDocumentRepository, "get_source_bundle", return_value=docx_bundle(False, True)), \
             patch.object(vision.TemplateFileStore, "read", return_value=plain.getvalue()):
            self.assertEqual(vision.manifest(docx_session(False)), [])

    def test_word_pictures_without_preview_require_checked_text(self):
        from services.requirements.sources import collect_sources
        with self.assertRaises(ValueError) as caught:
            collect_sources(docx_session(True), {"taught_scope": {"topics": ["1-8课"]}},
                            bundle_loader=lambda _tid: docx_bundle(True, False),
                            file_store=type("S", (), {"read": lambda self, key: docx_with_picture()})())
        self.assertIn("核对完整文字", str(caught.exception))

    def test_word_pictures_with_preview_keep_their_text_source(self):
        from services.requirements.sources import collect_sources
        sources = collect_sources(docx_session(True), {"taught_scope": {"topics": ["1-8课"]}},
                                  bundle_loader=lambda _tid: docx_bundle(True, True),
                                  file_store=type("S", (), {"read": lambda self, key: docx_with_picture()})())
        self.assertEqual([row["id"] for row in sources], ["scope:0", "file:d1:0"])


if __name__ == "__main__":
    unittest.main()
