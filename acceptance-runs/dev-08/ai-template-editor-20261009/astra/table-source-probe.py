"""Physical 2x2 DOCX table probe; grouping here is synthetic, never AI evidence."""
from pathlib import Path
import os,sys,json,hashlib
ROOT=Path(__file__).resolve().parents[4];sys.path.insert(0,str(ROOT));os.environ['ZHIJUAN_SKIP_DOTENV']='1'
os.environ['ZHIJUAN_SOFFICE_PATH']='/Users/fangzengxing/.cache/codex-runtimes/codex-primary-runtime/dependencies/native/libreoffice-headless/libreoffice/LibreOfficeDev.app/Contents/MacOS/soffice'
from services.template_search.storage import validate_files,TemplateFileStore
from services.template_documents.source_bundle import prepare_source_bundle
from services.template_documents.source_tables import coalesce_tables
out=Path(__file__).parent;p=out/'synthetic'/'table-two-questions.docx';data=p.read_bytes()
bundle=prepare_source_bundle(validate_files([(p.name,data)]),'astra-table-two-questions',TemplateFileStore(out/'table-source-assets'))
(out/'table-source-bundle.json').write_text(json.dumps(bundle,ensure_ascii=False,indent=2)+'\n')
sources=[s for s in bundle['segments'] if s.get('table_cell')]
assert len(sources)==4
blocks=[{'id':'test:'+s['source_id'],'type':'text','origin':'source','text':s['text'],'rows':None,'asset_id':None,'source_ids':[s['source_id']],'source_anchor':{k:s.get(k) for k in ('asset_id','page','paragraph_id','bbox')}} for s in sources]
payload={'document':{'document':{'blocks':blocks},'sections':[]},'answers':[]}
merged=coalesce_tables(payload,bundle['segments']);table=merged['document']['document']['blocks'];assert len(table)==1 and table[0]['type']=='table';assert table[0]['rows']==[['项目','数量'],['甲组','12']]
negative={'document':{'document':{'blocks':blocks[:2]},'sections':[{'blocks':blocks[2:],'materials':[],'questions':[]}]},'answers':[]}
unmerged=coalesce_tables(negative,bundle['segments']);assert all(b['type']=='text' for b in unmerged['document']['document']['blocks']+unmerged['document']['sections'][0]['blocks'])
r={'sha256':hashlib.sha256(data).hexdigest(),'complete':bundle['complete'],'errors':bundle['errors'],'pages':len(bundle['pages']),'table_cell_sources':len(sources),'source_ids':[s['source_id'] for s in sources],'restored_rows':table[0]['rows'],'all_source_ids_preserved':table[0]['source_ids']==[s['source_id'] for s in sources],'split_container_not_guessed':True,'visual_fallbacks':len([s for s in bundle['segments'] if s.get('visual_fallback')]),'model_calls':0,'scope':'Source physical extraction and coalesce helper only; semantic assignment and AI not tested.'}
(out/'table-source-probe.json').write_text(json.dumps(r,ensure_ascii=False,indent=2)+'\n');print(r)
