"""Independent regressions separating source quotations from copied questions."""
import hashlib
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))
from services.validators.originality import check_originality

OUT = Path(__file__).resolve().parent
original = json.loads((OUT / "originality-question-copy-initial.json").read_text())["synthetic_source_question"]
quote = "清风徐来，水波不兴。举酒属客，诵明月之诗，歌窈窕之章。"
question_quote = "苏子愀然，正襟危坐，而问客曰：“何为其然也？”"
cases = [("copied-modern-question", original, original, "FAIL"),
         ("high-similarity-question", original.replace("第二段", "第三段"), original, "REVIEW"),
         ("poetry-quotation", quote, quote, "REVIEW"),
         ("poetry-quotation-with-rhetorical-question", question_quote, question_quote, "REVIEW")]
records = []
for name, text, source, expected in cases:
    public = {"kind": "material_group" if "quotation" in name else "short_answer",
              "prompt": [{"type": "text", "text": text}], "options": [], "children": []}
    actual = check_originality(public, [source],
        {"chinese_binding": {"kind": "poetry", "allowed_works": ["《赤壁赋》苏轼"]}})
    records.append({"case": name, "public": public, "reference_text": [source],
                    "expected": expected, "actual": actual, "status": "PASS" if actual[0] == expected else "FAIL"})
for position in ("material-parent", "material-child"):
    child = {"kind": "short_answer", "prompt": [{"type": "text", "text": original}], "options": [], "children": []}
    public = {"kind": "material_group", "prompt": [{"type": "text", "text": original if position == "material-parent" else "新的合成阅读材料。"}],
              "options": [], "children": [child] if position == "material-child" else []}
    actual = check_originality(public, [original], {"chinese_binding": {"kind": "poetry"}})
    records.append({"case": position + "-copied-modern-question", "public": public, "reference_text": [original],
                    "expected": "FAIL", "actual": actual, "status": "PASS" if actual[0] == "FAIL" else "FAIL"})
long_quote = json.loads((OUT / "originality-long-quotation-initial.json").read_text())
modern_material = "青少年志愿者在周末来到社区，把闲置图书分类整理，再根据居民需要送到公共书架。"
extra = [("long-source-labelled-quotation", long_quote["public"], long_quote["reference_text"], "REVIEW", True),
         ("source-labelled-copied-question", {"kind": "material_group", "prompt": [
             {"type": "text", "text": "阅读《赤壁赋》节选。"}, {"type": "text", "text": original}],
             "options": [], "children": []}, [original], "FAIL", True),
         ("modern-material-copy", {"kind": "material_group", "prompt": [
             {"type": "text", "text": modern_material}], "options": [], "children": []}, [modern_material], "FAIL", False)]
for name, public, reference, expected, poetry in extra:
    slot = {"chinese_binding": {"kind": "poetry", "allowed_works": ["《赤壁赋》苏轼"]}} if poetry else {}
    actual = check_originality(public, reference, slot)
    records.append({"case": name, "public": public, "reference_text": reference,
                    "expected": expected, "actual": actual, "status": "PASS" if actual[0] == expected else "FAIL"})
result = {"executor": "GPT-6-Astra", "model_calls": False,
          "source_hash": hashlib.sha256((ROOT / "services/validators/originality.py").read_bytes()).hexdigest(),
          "checks": records}
(OUT / sys.argv[1]).write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n")
print(json.dumps([{key: item[key] for key in ("case", "expected", "actual", "status")}
                  for item in records], ensure_ascii=False))
raise SystemExit(int(any(item["status"] != "PASS" for item in records)))
