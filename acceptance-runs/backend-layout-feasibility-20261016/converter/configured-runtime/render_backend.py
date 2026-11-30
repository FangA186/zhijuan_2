"""Validate the actual app-loaded converter path, without overriding config or isolation."""
import hashlib
import json
import os
from pathlib import Path
import shutil

# This loads .env through exactly the application's loader. Never print Settings/env.
from services.api.settings import settings as application_settings
from services.template_documents.source_conversion import docx_to_pdf, isolated_command
from pypdf import PdfReader

root=Path('acceptance-runs/backend-layout-feasibility-20261016/converter/configured-runtime')
source=Path('acceptance-runs/native-word-20261016/development-v6/student.docx')
configured=os.getenv('ZHIJUAN_SOFFICE_PATH') or shutil.which('soffice')
executable=Path(configured).resolve() if configured else None
profile={'application_loader':'services.api.settings._load_env_file',
 'converter_path_override':False,'configured_converter_path':configured,
 'resolved_converter_path':str(executable) if executable else None,
 'isolated_runtime_root':str(executable.parents[2]) if executable else None,
 'source_sha256':hashlib.sha256(source.read_bytes()).hexdigest(),
 'resource_limits':{'tree_rss':1024**3,'available_floor':4*1024**3,'no_progress_seconds':90},
 'network_and_user_file_isolation_modified':False}
if executable:
 command=isolated_command(executable,root.resolve(),['--version'])
 profile['isolated_command_prefix']=command[:1]
 profile['sandbox_profile_inspection_scope']='Constructed with audit directory only; real converter uses fresh temporary root.'
 profile['sandbox_profile_template_inspection']=command[2] if command[0].endswith('sandbox-exec') else None
(root/'configured-profile.json').write_text(json.dumps(profile,indent=2))
(root/'progress.txt').write_text('application_config_loaded_converter_identified')
try:
 raw=source.read_bytes()
 pdf=docx_to_pdf(raw,timeout_seconds=85)
 (root/'backend-student.pdf').write_bytes(pdf)
 reader=PdfReader(root/'backend-student.pdf')
 result={'entry':'services.template_documents.source_conversion.docx_to_pdf',
  'source_sha256':profile['source_sha256'],
  'pages':len(reader.pages),'page_sizes':[[float(p.mediabox.width),float(p.mediabox.height)] for p in reader.pages],
  'source_bytes_unchanged':source.read_bytes()==raw,'api_or_job_called':False}
 (root/'backend-student.json').write_text(json.dumps(result,indent=2))
 (root/'progress.txt').write_text('configured_backend_render_completed')
 print(json.dumps({'status':'RENDERED','pages':len(reader.pages)}))
except Exception as exc:
 (root/'failure.json').write_text(json.dumps({'status':'FAILED','type':type(exc).__name__,
     'detail':str(exc),'configuration_or_isolation_changed':False},indent=2))
 raise
