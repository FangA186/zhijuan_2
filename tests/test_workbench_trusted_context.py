import unittest
from types import SimpleNamespace
from unittest.mock import patch

from services.workbench.context_catalog import trusted_command_context
from services.regions import list_regions


class TrustedContextTests(unittest.TestCase):
    def test_vocab_only_material_and_region_are_bounded_and_trusted(self):
        material = SimpleNamespace(id="supplement-id", title="教材英语九年级上册",
            stage_name="初中", grade_name="九年级", subject_name="英语", subject_id="en",
            edition_name="人教版", term_name="上册", is_visible=True, has_vocab=True)

        class Repo:
            _vocab_by_material_id = {"supplement-id": {}}
            def get_all_materials(self): return []
            def get_material_by_id(self, material_id): return material if material_id == "supplement-id" else None
            def get_material_vocab(self, material_id):
                return {"images": [{"filename": "vocab-116.jpg", "page_num": 116,
                    "order": 1, "folder_path": "/private/path"}]}

        with patch("services.workbench.context_catalog.curriculum_service.repo", Repo()):
            context = trusted_command_context("浙江杭州 九年级 人教版 英语", {}, {})
        self.assertEqual(context["curriculum_options"][0]["material_id"], "supplement-id")
        self.assertEqual(context["curriculum_options"][0]["vocab_pages"],
            [{"filename": "vocab-116.jpg", "page_num": 116, "order": 1}])
        self.assertNotIn("private/path", str(context))
        regions = context["region_options"]
        self.assertEqual(regions["data_version"], list_regions()["data_version"])
        self.assertTrue(any("浙江" in item["name"] for item in regions["provinces"]))
        self.assertTrue(any("杭州" in item["city"] for item in regions["cities"]))
        self.assertIn("required", context["exam_spec_contract"])


if __name__ == "__main__": unittest.main()
