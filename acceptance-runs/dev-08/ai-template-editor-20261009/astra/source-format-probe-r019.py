"""Real local source preprocessing, synthetic answer-free inputs; zero model/DB."""
from pathlib import Path
import os,json,hashlib,sys,time
ROOT=Path(__file__).resolve().parents[4];sys.path.insert(0,str(ROOT))
os.environ['ZHIJUAN_SKIP_DOTENV']='1'
os.environ['ZHIJUAN_PDFTOTEXT_PATH']='/Users/fangzengxing/.cache/codex-runtimes/codex-primary-runtime/dependencies/native/poppler/poppler/bin/pdftotext'
from services.template_search.storage import TemplateFileStore,validate_files
from services.template_documents.source_bundle import prepare_source_bundle
OUT=Path(__file__).parent/'source-format-r019';OUT.mkdir(exist_ok=True);SAMPLES=Path(__file__).parent/'synthetic'
cases={'text_pdf':['text-complex.pdf'],'scan_pdf':['scanned-complex.pdf'],'mixed_pdf':['mixed-text-image.pdf'],'multi_image':['scan-page-1.png','scan-page-2.png']}
rows=[]
for label,names in cases.items():
 start=time.monotonic();files=[(n,(SAMPLES/n).read_bytes()) for n in names]
 bundle=prepare_source_bundle(validate_files(files),'astra-'+label,TemplateFileStore(OUT/'source-assets'))
 (OUT/f'source-format-{label}.json').write_text(json.dumps(bundle,ensure_ascii=False,indent=2)+'\n')
 text='\n'.join(s['text'] for s in bundle['segments'])
 row={'case':label,'complete':bundle['complete'],'errors':bundle['errors'],'pages':len(bundle['pages']),'segments':len(bundle['segments']),'kind_counts':{k:sum(s['kind']==k for s in bundle['segments']) for k in {s['kind'] for s in bundle['segments']}},'ocr_pages':[p['page'] for p in bundle['pages'] if p['ocr_used']],'alpha_present':'PAGE_ONE_ALPHA' in text,'beta_present':'PAGE_TWO_BETA' in text,'asset_roles':[a['role'] for a in bundle['assets']],'elapsed_seconds':round(time.monotonic()-start,2)}
 rows.append(row);print(json.dumps(row,ensure_ascii=False),flush=True)
(OUT/'source-format-results.json').write_text(json.dumps(rows,ensure_ascii=False,indent=2)+'\n')
