"""English scope snapshots use only exact catalog or local upload assets."""
import copy
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from jsonschema import Draft202012Validator

from services.curriculum import curriculum_service
from services.curriculum.models import TextbookMaterial
from services.exam.english_constraints import build_english_constraints, validate_english_constraints
from services.exam.english_vocab_sources import selected_pages
from services.exam.spec_validation import VALIDATOR


def material(subject="英语"):
    return TextbookMaterial(id="book-en", title="初中英语七年级上册", dims={
        "zxxxd": {"id": "junior", "name": "初中"}, "zxxxk": {"id": "english", "name": subject},
        "zxxnj": {"id": "grade-7", "name": "七年级"}, "zxxbb": {"id": "edition", "name": "人教版"},
        "zxxcc": {"id": "volume", "name": "七年级上册"}, "zxxxjjc": {"name": "新教材"}})


def png():
    return b"\x89PNG\r\n\x1a\n" + b"fixture-pixels"


class Repo:
    def __init__(self, root, image_count=1, subject="英语"):
        self.vocab_images_base = root
        self._vocab_by_material_id = {"book-en": {"images": []}}
        self._materials = material(subject)
        for index in range(1, image_count + 1):
            name = f"page-{index}.png"
            self._vocab_by_material_id["book-en"]["images"].append({"filename": name,
                "page_num": index, "order": index, "rel_path": f"book-en/{name}",
                "url": f"/v1/curriculum/materials/book-en/vocab/images/{name}"})
            path = root / "book-en" / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(png())

    def ensure_loaded(self):
        return None

    def get_material_by_id(self, value):
        return self._materials if value == "book-en" else None

    def get_all_materials(self):
        return [self._materials]

    def get_vocab_image_path(self, material_id, filename):
        if material_id != "book-en":
            return None
        candidate = self.vocab_images_base / "book-en" / filename
        return candidate if candidate.is_file() else None


def spec():
    return {"subject_code": "ENGLISH", "subject_label": "英语", "stage": "junior",
            "grade_label": "七年级", "module": "七年级上册", "material_id": "book-en"}


class EnglishConstraintsTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        self.repo = Repo(self.root / "official")
        self.repo.vocab_images_base.mkdir(parents=True, exist_ok=True)
        self.repo._vocab_by_material_id["book-en"]["images"][0]["rel_path"] = "book-en/page-1.png"
        self.repo._vocab_by_material_id["book-en"]["images"][0]["url"] = "/v1/curriculum/materials/book-en/vocab/images/page-1.png"
        self.patch_repo = patch.object(curriculum_service, "repo", self.repo)
        self.patch_repo.start()

    def tearDown(self):
        self.patch_repo.stop()
        self.temp.cleanup()

    def test_freezes_words_hashes_and_manual_review_from_exact_official_pages(self):
        text = "Word List\napple n. 苹果\nbook n. 书"
        with patch("services.exam.english_constraints.run_ocr", return_value=text):
            result = build_english_constraints(spec(), {"passage_themes": ["校园生活"]})
        self.assertEqual(result["allowed_vocabulary"], ["word", "list", "apple", "n", "book"])
        self.assertEqual(result["pages"][0]["source_kind"], "textbook_catalog")
        self.assertTrue(result["requires_manual_review"])
        self.assertIn("review_reason", result)
        self.assertNotIn("apple n. 苹果", json.dumps(result, ensure_ascii=False))
        self.assertTrue(validate_english_constraints(spec(), result))
        schema = {"$schema": VALIDATOR.schema["$schema"], "$defs": VALIDATOR.schema["$defs"],
                  **VALIDATOR.schema["$defs"]["EnglishConstraints"]}
        Draft202012Validator(schema).validate(result)

    def test_rejects_forged_url_and_path_for_registered_image(self):
        page = copy.deepcopy(self.repo._vocab_by_material_id["book-en"]["images"][0])
        page["url"] = "https://example.invalid/vocab.png"
        with self.assertRaisesRegex(ValueError, "目录不一致"):
            selected_pages(self.repo._vocab_by_material_id["book-en"],
                           {"is_vocab_customized": True, "active_vocab_images": [page]})

    def test_rejects_cross_textbook_file_unknown_to_selected_catalog(self):
        page = {"filename": "other-book.png", "page_num": 1, "order": 1}
        with self.assertRaisesRegex(ValueError, "当前教材目录或本地上传"):
            selected_pages(self.repo._vocab_by_material_id["book-en"],
                           {"is_vocab_customized": True, "active_vocab_images": [page]})

    def test_rejects_custom_path_traversal_and_external_urls(self):
        for page in ({"filename": "custom_../x.png", "page_num": 1, "order": 1},
                     {"filename": "custom_words.png", "page_num": 1, "order": 1,
                      "url": "https://example.invalid/vocab.png"}):
            with self.subTest(page=page), self.assertRaises(ValueError):
                selected_pages(self.repo._vocab_by_material_id["book-en"],
                    {"is_vocab_customized": True, "active_vocab_images": [page]})

    def test_custom_upload_is_reloaded_from_safe_local_directory_and_marked(self):
        uploads = self.root / "uploads"
        uploads.mkdir()
        name = "custom_100_abcdef12_words.png"
        (uploads / name).write_bytes(png())
        config = {"is_vocab_customized": True, "active_vocab_images": [{"filename": name,
            "page_num": 1, "order": 1, "rel_path": f"custom/{name}",
            "url": f"/v1/curriculum/vocab/custom-images/{name}"}]}
        with patch("services.exam.english_vocab_sources.CUSTOM_VOCAB_DIR", uploads), \
             patch("services.exam.english_constraints.run_ocr", return_value="Word List\napple n. 苹果"):
            result = build_english_constraints(spec(), config)
        self.assertEqual(result["pages"][0]["source_kind"], "teacher_uploaded")

    def test_rejects_unverifiable_ocr_wrong_curriculum_and_empty_words(self):
        with patch("services.exam.english_constraints.run_ocr", return_value=""):
            with self.assertRaisesRegex(ValueError, "未识别"):
                build_english_constraints(spec())
        wrong_repo = Repo(self.repo.vocab_images_base, subject="数学")
        with patch.object(curriculum_service, "repo", wrong_repo), \
             patch("services.exam.english_constraints.run_ocr", return_value="Word List apple"):
            with self.assertRaises(ValueError):
                build_english_constraints(spec())

    def test_rejects_missing_exact_textbook_vocabulary_catalog(self):
        self.repo._vocab_by_material_id.clear()
        with self.assertRaisesRegex(ValueError, "没有已登记的词表图片"):
            build_english_constraints(spec())

    def test_hash_and_book_mismatch_are_rejected(self):
        with patch("services.exam.english_constraints.run_ocr", return_value="Word List apple"):
            result = build_english_constraints(spec())
        changed = copy.deepcopy(result)
        changed["allowed_vocabulary"].append("fraud")
        with self.assertRaisesRegex(ValueError, "哈希"):
            validate_english_constraints(spec(), changed)
        with self.assertRaisesRegex(ValueError, "不一致"):
            validate_english_constraints({**spec(), "material_id": "other"}, result)

    def test_limits_default_page_count_before_ocr(self):
        many = Repo(self.repo.vocab_images_base, image_count=16)
        with patch.object(curriculum_service, "repo", many):
            with self.assertRaisesRegex(ValueError, "1至15页"):
                build_english_constraints(spec())

    def test_limits_total_bytes_before_ocr_of_overflow_page(self):
        many = Repo(self.repo.vocab_images_base, image_count=3)
        payload = b"x" * (14 * 1024 * 1024)
        with patch.object(curriculum_service, "repo", many), \
             patch("services.exam.english_constraints.read_page", return_value=(Path("/tmp/page"), payload)), \
             patch("services.exam.english_constraints.run_ocr", return_value="Word List apple") as ocr:
            with self.assertRaisesRegex(ValueError, "40MB"):
                build_english_constraints(spec())
        self.assertEqual(ocr.call_count, 2)

    def test_limits_ocr_output_and_distinct_words(self):
        with patch("services.exam.english_constraints.run_ocr", return_value="Word List " + "apple " * 30_000):
            with self.assertRaisesRegex(ValueError, "文本超过"):
                build_english_constraints(spec())
        def alpha(value):
            text = ""
            while True:
                value, digit = divmod(value, 26)
                text = chr(97 + digit) + text
                if not value:
                    return "w" + text
        too_many = "Word List " + " ".join(alpha(n) for n in range(5001))
        with patch("services.exam.english_constraints.run_ocr", return_value=too_many):
            with self.assertRaisesRegex(ValueError, "5000个"):
                build_english_constraints(spec())


if __name__ == "__main__":
    unittest.main()
