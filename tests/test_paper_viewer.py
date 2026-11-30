"""Small read-only and path-boundary check for the paper viewer."""
import json
import tempfile
import threading
import unittest
from pathlib import Path
from urllib.error import HTTPError
from urllib.request import ProxyHandler, build_opener
from unittest.mock import patch

from tools import paper_viewer

urlopen = build_opener(ProxyHandler({})).open  # All requests target the temporary loopback fixture.


class PaperViewerTest(unittest.TestCase):
    def test_catalog_preview_and_path_boundary(self):
        with tempfile.TemporaryDirectory() as temporary:
            repo = Path(temporary)
            root = repo / "reference-papers"
            root.mkdir()
            paper = root / "数学" / "paper.pdf"
            paper.parent.mkdir()
            paper.write_bytes(b"%PDF-1.4\nexample")
            word = root / "语文" / "paper.docx"
            word.parent.mkdir()
            word.write_bytes(b"docx placeholder")
            image_dir = root / "图片"
            image_dir.mkdir()
            (image_dir / "page-001.jpg").write_bytes(b"image one")
            (image_dir / "page-002.jpg").write_bytes(b"image two")
            outside = repo / "secret.pdf"
            outside.write_bytes(b"private")
            (root / "escape.pdf").symlink_to(outside)
            rows = [
                {"source_title": "本地测试卷", "local_path": "reference-papers/数学/paper.pdf",
                 "curriculum_dimensions": {"stage": "小学", "subject": "数学"}},
                {"source_title": "越界文件", "local_path": "reference-papers/escape.pdf"},
                {"source_title": "Word 测试卷", "local_path": "reference-papers/语文/paper.docx"},
                {"source_title": "图片测试卷", "local_path": "reference-papers/图片/page-001.jpg"},
            ]
            (root / "catalog.json").write_text(json.dumps({"papers": rows}), encoding="utf-8")
            with patch.object(paper_viewer, "REPO", repo), patch.object(paper_viewer, "PAPERS", root):
                self.assertEqual(paper_viewer.paper_files("reference-papers/数学/paper.pdf"), [paper.resolve()])
                self.assertEqual(paper_viewer.paper_files("reference-papers/escape.pdf"), [])
                self.assertEqual(paper_viewer.paper_files("reference-papers/../secret.pdf"), [])
                server = paper_viewer.ThreadingHTTPServer(("127.0.0.1", 0), paper_viewer.Handler)
                thread = threading.Thread(target=server.serve_forever, daemon=True)
                thread.start()
                base = f"http://127.0.0.1:{server.server_port}"
                try:
                    with urlopen(base + "/api/papers") as response:
                        entries = json.load(response)["papers"]
                    self.assertEqual(len(entries), 4)
                    self.assertEqual(entries[1]["files"], [])
                    self.assertEqual(len(entries[3]["files"]), 2)
                    with urlopen(base + entries[0]["files"][0]["url"]) as response:
                        self.assertEqual(response.read(), paper.read_bytes())
                        self.assertEqual(response.headers["Content-Type"], "application/pdf")
                    with urlopen(base + entries[2]["files"][0]["url"]) as response:
                        self.assertIn("attachment", response.headers["Content-Disposition"])
                    with urlopen(base + entries[3]["files"][1]["url"]) as response:
                        self.assertEqual(response.read(), b"image two")
                    with self.assertRaises(HTTPError) as rejected:
                        urlopen(base + "/file/unknown/0")
                    self.assertEqual(rejected.exception.code, 404)
                    rejected.exception.close()
                finally:
                    server.shutdown()
                    server.server_close()


if __name__ == "__main__":
    unittest.main()
