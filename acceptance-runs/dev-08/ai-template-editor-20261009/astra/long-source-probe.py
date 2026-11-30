"""Local long source boundary probe; no provider call or database."""
from pathlib import Path
import os,sys,json,hashlib
ROOT=Path(__file__).resolve().parents[4];sys.path.insert(0,str(ROOT));os.environ['ZHIJUAN_SKIP_DOTENV']='1';os.environ['ZHIJUAN_SOFFICE_PATH']='/Users/fangzengxing/.cache/codex-runtimes/codex-primary-runtime/dependencies/native/libreoffice-headless/libreoffice/LibreOfficeDev.app/Contents/MacOS/soffice'
from services.template_search.storage import validate_files,TemplateFileStore
from services.template_documents.source_bundle import prepare_source_bundle
from services.template_documents.parse_mapping import compact_source_input
out=Path(__file__).parent;source=out/'synthetic'/'long-two-materials-fifteen-questions.docx';data=source.read_bytes();bundle=prepare_source_bundle(validate_files([(source.name,data)]),'astra-long-two-materials',TemplateFileStore(out/'long-source-assets'))
compact,aliases=compact_source_input(bundle['segments'],'astra-long-two-materials');wire=json.dumps({'template_id':'astra-long-two-materials','source_segments':compact,'context_only_segments':[]},ensure_ascii=False).encode()
r={'sha256':hashlib.sha256(data).hexdigest(),'complete':bundle['complete'],'errors':bundle['errors'],'pages':len(bundle['pages']),'segments':len(bundle['segments']),'source_characters':sum(len(s.get('text','')) for s in bundle['segments']),'compact_utf8_bytes':len(wire),'within_80k':len(wire)<80000,'aliases':len(aliases),'model_calls':0}
assert r['source_characters']>16000 and r['within_80k'] and r['complete'];(out/'long-source-bundle.json').write_text(json.dumps(bundle,ensure_ascii=False,indent=2)+'\n');(out/'long-source-probe.json').write_text(json.dumps(r,ensure_ascii=False,indent=2)+'\n');print(r)
