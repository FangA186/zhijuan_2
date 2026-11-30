"""Layout-only placeholders, NOT generated student questions and NEVER delivered."""
import copy,json,traceback
from pathlib import Path
from services.api.settings import settings
from services.workbench.pdf_component_requirements import attach_pdf_requirements
from services.exam.generation_context import public_leaf_skeleton
from services.exam.student_generation_skeleton import apply_shape
from services.diagram_assets import materialize_public_candidate
from services.workbench.pdf_component_renderer import render_pdf_components
root=Path(__file__).parent;binding=json.loads((root/'yunnan-component-compiled.json').read_text());plan=json.loads((root/'yunnan-saved-blueprint.json').read_text());structure=json.loads((root/'yunnan-repair-state.json').read_text())['state']['structure'];questions=[]
for slot in plan['slots']:
 s=attach_pdf_requirements(slot,binding);identifier='q'+str(s['order']);public=public_leaf_skeleton(s,identifier)
 if s['kind']=='material_group':public.update(score_x100=0,material_group_id=s['material_group_id'],material_ids=[s['material_group_id']],children=[public_leaf_skeleton(c,f'{identifier}.{i+1}',s['material_group_id']) for i,c in enumerate(s['child_slots'])])
 apply_shape(public,s)
 def fill(q,contract):
  reqs={r['component_path']:r for r in contract['native_content_requirements']}
  for prefix,blocks in [('prompt',q['prompt'])]+[(f"option/{o['id']}",o['content']) for o in q['options']]:
   for i,b in enumerate(blocks):
    if b['type']=='text':
     req=reqs[f'{prefix}/{i}'];scores=req.get('native_printed_score_parts',[]);b['text']='验' if not scores else ''.join(f'验（{v/100:g}分）' for v in scores)
  for child,c in zip(q['children'],contract.get('child_slots',[])):fill(child,c)
 fill(public,s);questions.append(materialize_public_candidate({'public':public})['public'])
try:
 manifests=json.loads((root/'yunnan-reviewed-furniture-manifest.json').read_text())
 backgrounds={m['page']:{'png':(root/'yunnan-reviewed-furniture'/f"{m['page']}.png").read_bytes(),'sha256':m['retained_sha256']} for m in manifests}
 docx,pdf,report=render_pdf_components(binding,questions,plan['canonical_spec'],structure,reviewed_backgrounds=backgrounds)
 report['evidence_scope']='LAYOUT_PLACEHOLDERS_ONLY_NOT_STUDENT_ACCEPTANCE'
 (root/'yunnan-frame-rehearsal.docx').write_bytes(docx);(root/'yunnan-frame-rehearsal.pdf').write_bytes(pdf)
 (root/'yunnan-frame-rehearsal-report.json').write_text(json.dumps(report,ensure_ascii=False,indent=2));print('FRAME_REHEARSAL_READY',report['page_count'])
except Exception as e:
 traceback.print_exc()
 if getattr(e,'candidate_pdf',None):(root/'yunnan-frame-rehearsal-failed.pdf').write_bytes(e.candidate_pdf)
 if hasattr(e,'fit_report'):(root/'yunnan-frame-rehearsal-failure.json').write_text(json.dumps(e.fit_report,ensure_ascii=False,indent=2))
