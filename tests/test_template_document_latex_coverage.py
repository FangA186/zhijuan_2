"""LaTeX-only math blocks count as preserved document and answer content."""
import unittest

from services.template_documents.validation import _block_source_ids, validate_coverage
from tests.test_template_documents import document


class LatexCoverageTests(unittest.TestCase):
    def test_latex_only_public_block_covers_source(self):
        doc = document()
        block = doc["sections"][0]["questions"][0]["blocks"][0]
        block.update(text=None, latex="x^2 + 1")
        self.assertEqual(_block_source_ids(doc), {"s1"})

    def test_latex_only_private_answer_covers_source(self):
        doc = document()
        doc["sections"][0]["questions"][0]["blocks"] = []
        doc["source_handling"][0].update(disposition="answer", node_id=None)
        answer = {"question_id": "q1", "source_ids": ["s1"], "blocks": [{
            "id": "a1", "type": "math", "origin": "source", "text": None,
            "latex": "x^2 + 1", "rows": None, "asset_id": None, "source_ids": ["s1"],
            "source_anchor": {"asset_id": "asset-1", "page": 1, "paragraph_id": "p1", "bbox": None}}]}
        validate_coverage(doc, {"answers": [answer], "unclassified": []}, {"s1"})


if __name__ == "__main__":
    unittest.main()
