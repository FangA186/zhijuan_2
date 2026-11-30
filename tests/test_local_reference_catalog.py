from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from services.workbench.local_reference_catalog import ROOT_NAMES, media_type, read_entry, scan, search


class ReferenceLibraryTests(unittest.TestCase):
    def test_filter_search_and_replaced_directory(self):
        with TemporaryDirectory() as temp:
            desktop = Path(temp)
            folder = desktop / ROOT_NAMES[0] / "天津卷" / "数学"
            folder.mkdir(parents=True)
            for name in ["真题.doc", "真题及答案.pdf", "数学答案.pdf", "卷（缺22-23题）.doc",
                         "~$试卷.docx", "损坏.pdf", "真题.rar", "旧卷（解析卷）.doc"]:
                (folder / name).write_bytes(b"paper")
            entries = scan(desktop)
            result = search(entries, ROOT_NAMES[0], "天津卷", "数学 真题", 0)
            self.assertEqual(result["total"], 2)
            self.assertEqual(result["folders"], ["数学"])
            entry = next(iter(entries.values()))
            self.assertEqual(read_entry(entry, desktop), b"paper")
            folder.rename(folder.with_name("old"))
            folder.symlink_to(folder.with_name("old"), target_is_directory=True)
            with self.assertRaises(OSError):
                read_entry(entry, desktop)

    def test_file_media_types_match_extensions(self):
        self.assertEqual(media_type("a.pdf"), "application/pdf")
        self.assertEqual(media_type("A.DOCX"),
                         "application/vnd.openxmlformats-officedocument.wordprocessingml.document")
        self.assertEqual(media_type("scan.JPG"), "image/jpeg")
        self.assertEqual(media_type("paper.rar"), "application/octet-stream")

    def test_facets_use_exam_labels_and_combine_conditions(self):
        root = ROOT_NAMES[-1]
        with TemporaryDirectory() as temp:
            base = Path(temp) / root / "高考化学《全国高考真题大合集》1990-2025" / "2008-2025·（云南）化学高考真题"
            base.mkdir(parents=True)
            for name in ["2023年高考理综（新课标Ⅱ）.doc", "2024年高考化学（海南宁夏）.doc",
                         "2024年高考化学（陕晋青宁卷）.doc", "无日期化学试卷.doc"]:
                (base / name).write_bytes(b"paper")
            entries = scan(Path(temp))
            match = search(entries, year="2023", subject="理综", region="云南")
            self.assertEqual(match["total"], 1)
            self.assertIn("全国卷", match["items"][0]["regions"])
            self.assertEqual(search(entries, year="2024", region="海南")["total"], 1)
            self.assertEqual(search(entries, year="2024", region="青海")["total"], 1)
            self.assertEqual(search(entries, year="2024", region="云南")["total"], 0)
            self.assertEqual(search(entries, year="2025")["total"], 0)
            self.assertEqual(search(entries, year="未标明", region="云南")["total"], 1)
