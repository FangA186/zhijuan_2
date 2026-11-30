"""Isolated MinerU process (pinned environment independent from the API)."""

from importlib.metadata import version
from pathlib import Path
import sys
import json
from runpy import run_path


def main():
    if version("mineru") != "4.0.12":
        raise RuntimeError("unexpected MinerU version")
    from mineru.parser import parse
    from mineru.parser.writer import FileBasedDataWriter

    source = Path(sys.argv[1])
    result = parse(
        source, tier="flash" if source.suffix == ".docx" else "basic", image_analysis=False, ocr_mode="auto"
    )
    result.save(FileBasedDataWriter("export"))
    try:
        normalize = run_path(str(Path(__file__).with_name("svg_export.py")))["normalize_svg_assets"]
        normalize(Path("export").resolve())
    except Exception:
        Path("error.json").write_text(json.dumps({"code": "MINERU_IMAGE_INVALID"}))
        raise


if __name__ == "__main__":
    main()
