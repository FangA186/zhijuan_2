"""Private original-text measurement, not a student output or a new model call."""
import json
from pathlib import Path
from services.api.settings import settings
from services.reference_layout.pdf_source_font_calibration import calibrate_source_fonts
r=Path(__file__).parent;source=json.loads((r/'yunnan-component-source-record.json').read_text())
rows=calibrate_source_fonts(source);(r/'yunnan-source-font-calibration.json').write_text(json.dumps(rows,ensure_ascii=False,indent=2))
print('Calibrated',len(rows),'source line/style samples')
