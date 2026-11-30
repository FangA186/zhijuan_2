"""Unit tests for multi-file and multi-image exam template parsing."""
import base64
import unittest
from unittest.mock import patch
from fastapi.testclient import TestClient

from services.api.main import app
from services.exam.template_parser import template_service
from services.exam.template_parser_images import is_image_file


class TestMultiImageTemplateParser(unittest.TestCase):
    def setUp(self):
        self.client = TestClient(app)

    def test_is_image_file(self):
        self.assertTrue(is_image_file("exam_page1.png"))
        self.assertTrue(is_image_file("exam_page2.JPG"))
        self.assertTrue(is_image_file("scan.WEBP"))
        self.assertFalse(is_image_file("exam.docx"))
        self.assertFalse(is_image_file("exam.txt"))

    def test_chinese_exam_sections_recognized(self):
        paragraphs = [
            "2026年秋季学期九年级语文期末测试卷",
            "考试时间：120分钟  满分：120分",
            "一、积累与运用（共20分）",
            "1. 读下面语段，按要求完成题目。（4分）",
            "2. 古诗文名句默写。（8分）",
            "3. 名著阅读。（8分）",
            "二、古诗文阅读（共25分）",
            "4. 阅读下面文言文，完成各题。（15分）",
            "5. 古代诗歌鉴赏。（10分）",
            "三、现代文阅读（共35分）",
            "6. 散文阅读理解。（20分）",
            "7. 议论文阅读。（15分）",
            "四、写作（共40分）",
            "8. 请以《心中的阳光》为题，写一篇记叙文。（40分）",
        ]
        result = template_service.parse_multiple_files([("chinese_exam.txt", "\n".join(paragraphs).encode("utf-8"))])
        self.assertEqual(len(result["sections"]), 4)
        self.assertEqual(result["sections"][0]["title"], "一、积累与运用（共20分）")
        self.assertEqual(result["sections"][3]["title"], "四、写作（共40分）")
        self.assertEqual(result["sections"][3]["question_type"], "essay")

    @patch("services.exam.template_parser_images.run_ocr")
    def test_multi_image_ocr_flow(self, mock_ocr):
        mock_ocr.side_effect = [
            "2026学年上学期期中质量调研检测卷\n考试时间：100分钟 满分：100分\n一、选择题（每小题3分，共30分）\n1. 题目1\n2. 题目2",
            "二、填空题（每题4分，共20分）\n3. 题目3\n4. 题目4\n三、解答题（共50分）\n5. 题目5（25分）\n6. 题目6（25分）",
        ]

        files = [
            ("paper_page1.png", b"fake_png_data_1"),
            ("paper_page2.png", b"fake_png_data_2"),
        ]
        result = template_service.parse_multiple_files(files)
        self.assertEqual(mock_ocr.call_count, 2)
        self.assertEqual(len(result["sections"]), 3)
        self.assertEqual(result["sections"][0]["question_type"], "single_choice")
        self.assertEqual(result["sections"][1]["question_type"], "fill_blank")
        self.assertEqual(result["sections"][2]["question_type"], "solution")

    @patch("services.exam.template_parser_images.run_ocr")
    def test_api_multi_image_endpoint(self, mock_ocr):
        mock_ocr.return_value = "高一数学月考试卷\n一、单项选择题（共20分）\n1. 考查集合\n二、解答题（共80分）\n2. 考查函数"
        payload = {
            "files": [
                {
                    "filename": "page1.jpg",
                    "content_base64": base64.b64encode(b"img_bytes_1").decode(),
                },
                {
                    "filename": "page2.jpg",
                    "content_base64": base64.b64encode(b"img_bytes_2").decode(),
                },
            ]
        }
        res = self.client.post("/v1/exams/templates/parse", json=payload)
        self.assertEqual(res.status_code, 200)
        data = res.json()
        self.assertIn("sections", data)
        self.assertGreaterEqual(len(data["sections"]), 1)


if __name__ == "__main__":
    unittest.main()
