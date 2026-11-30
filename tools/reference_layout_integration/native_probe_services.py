"""Actual current service calls; no fake LOCKED/COMPLETED/certificates or DB access."""
import copy
import json

import jsonschema

from services.diagram_assets import diagram_asset_matches,render_counting_rods
from services.reference_layout.native_contract import build_contract
from services.workbench.generated_paper import _student_docx,render_generated_artifacts
from services.workbench.reference_layout_content import generated_content
from services.workbench.reference_layout_docx_source import reuse_source_package
from services.workbench.reference_layout_errors import LayoutRenderError
from services.workbench.reference_layout_renderer import render_reference_template
from .native_probe_contract import PUBLIC_SCHEMA,ROOT
from .native_probe_fixture import service_case


def observed(function):
    try:
        output=function()
        return {'returned':True,'output':output}
    except LayoutRenderError as error:
        return {'returned':False,'exception':type(error).__name__,'fit_report':error.fit_report}
    except (ValueError,RuntimeError) as error:
        return {'returned':False,'exception':type(error).__name__,'message':str(error)}


def run_service_cases(bundle):
    job,rows,record,structure=service_case()
    jsonschema.Draft202012Validator(PUBLIC_SCHEMA).validate(rows[0]['candidate']['public'])
    candidate_schema=json.loads((ROOT/'contracts/candidate.schema.json').read_text())
    jsonschema.Draft202012Validator(candidate_schema).validate(rows[0]['candidate'])
    content=generated_content(job,rows,record,structure)
    changed=copy.deepcopy(rows)
    changed[0]['candidate']['private']['answers'][0]['solution']=[{'type':'text','text':'DIFFERENT_PRIVATE_SENTINEL'}]
    jsonschema.Draft202012Validator(candidate_schema).validate(changed[0]['candidate'])
    private_independent=content==generated_content(job,changed,record,structure)
    results={'public_text_mapping':{'returned':True,'content':content,
             'private_independent':private_independent,'fixture_only':True,'full_candidate_schema_valid':True},
             'student_function_draft_gate':observed(lambda:_student_docx(job,rows,record,structure)),
             'generated_artifacts_no_completed_job':observed(lambda:render_generated_artifacts(job,rows,record,structure)),
             'renderer_draft_gate':observed(lambda:render_reference_template(record,content))}
    for kind,block in [('table',{'type':'table','headers':['栏目'],'rows':[['新材料']]}),
                       ('asset',{'type':'asset','asset_id':'a'*64,'alt':'新图像接口夹具'})]:
        inputs=service_case(block)
        jsonschema.Draft202012Validator(PUBLIC_SCHEMA).validate(inputs[1][0]['candidate']['public'])
        jsonschema.Draft202012Validator(candidate_schema).validate(inputs[1][0]['candidate'])
        results[f'public_{kind}_mapping']=observed(lambda values=inputs:generated_content(*values))
    source_record={'status':'DRAFT','source_files':[{'filename':bundle['source_manifest']['filename'],
        'sha256':bundle['source_manifest']['sha256']}]}
    results['actual_source_reuse']=observed(lambda:reuse_source_package(bundle['source_docx'],source_record,content,
        {'status':'UNSUPPORTED','accepted':False,'issues':[],'overflow':[],'page_count':0}))
    results['pinyin_diagram_materializer']=observed(lambda:render_counting_rods({'kind':'pinyin','syllables':['xīn']}))
    blocks=[block for question in bundle['public_projection']['questions'] for block in question['prompt']
            if block['type']=='asset']
    results['fixture_png_assets_current_trusted_validator']={'checked':len(blocks),
        'accepted':sum(diagram_asset_matches(block['asset_id'],block['alt']) for block in blocks),
        'scope':'Calls current trusted diagram validator, not just JSON Schema'}
    native=json.loads((ROOT/'acceptance-runs/four-library-20261015/native-sample/content.json').read_text())
    errors=[{'validator':error.validator,'path':list(error.path)} for error in
            jsonschema.Draft202012Validator(PUBLIC_SCHEMA).iter_errors(native)]
    results['native_payload_as_public_schema']={'valid':not errors,'errors':errors}
    schema,_=build_contract(bundle['structure'])
    errors=[{'validator':error.validator,'path':list(error.path)} for error in
            jsonschema.Draft202012Validator(schema).iter_errors(content)]
    results['legacy_renderer_content_as_native_schema']={'valid':not errors,'errors':errors}
    return results
