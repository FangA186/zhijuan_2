"""Contrived transport fixtures only: not authored exam or actual Hermes results."""
import hashlib
import io
from pathlib import Path

from PIL import Image,ImageDraw

from services.reference_layout.native_model import analyze
from .native_probe_contract import digest

ROOT=Path(__file__).resolve().parents[2]
SOURCE=ROOT/'uploads/templates/2b12d157-5b0c-43af-8928-ed2ad002d63a/80b2a523-f38c-4dba-a02f-0f9e669c100d.docx'


def question(number):
    return {'local_id':f'fixture-q{number:02}','kind':'short_answer','prompt':[],
            'options':[],'score_x100':100,'material_ids':[],'children':[],
            'answer_space_lines':0,'template_slot_id':f'fixture-s{number:02}'}


def bundle():
    model,_=analyze(SOURCE)
    questions={number:question(number) for number in range(1,21)}
    bindings={'source_sha256':model['source_sha256'],'structure_digest':digest(model),'text':{},'images':{}}
    for slot in model['slots']:
        if slot['fixed_response_rule']:
            continue
        parent=questions[slot['question'] or 1]
        selectors=[]
        for part,length in enumerate(slot['lengths']):
            # This explicit fragment transport is deliberately unlike today's
            # one semantic prompt/options output. It proves only adapter mechanics.
            value=f'合成接口片段{slot["id"]}-{part}'[:max(length,1)]
            selectors.append({'question_id':parent['local_id'],'block_index':len(parent['prompt'])})
            parent['prompt'].append({'type':'text','text':value})
        bindings['text'][slot['id']]=selectors
    assets={}
    dimensions=[(227,160),(227,160),(339,160),(227,160),(717,131),(543,142)]
    for index,(relationship,size) in enumerate(zip(model['student_image_ids'],dimensions)):
        image=Image.new('RGB',size,'white')
        ImageDraw.Draw(image).text((6,6),f'PUBLIC-FIXTURE-{index+1}',fill='black')
        buffer=io.BytesIO()
        image.save(buffer,format='PNG')
        raw=buffer.getvalue()
        identifier=hashlib.sha256(raw).hexdigest()
        assets[identifier]={'sha256':identifier,'media_type':'image/png','data':raw}
        parent=questions[9 if index<4 else (12 if index==4 else 18)]
        bindings['images'][relationship]={'question_id':parent['local_id'],'block_index':len(parent['prompt'])}
        parent['prompt'].append({'type':'asset','asset_id':identifier,'alt':f'合成接口占位图{index+1}，非正式试卷'})
    return {'source_docx':SOURCE.read_bytes(),'source_manifest':{'filename':SOURCE.name,
            'sha256':model['source_sha256']},'structure':model,'bindings':bindings,
            'public_projection':{'questions':list(questions.values())},'public_assets':assets}


def service_case(block=None):
    public=question(1)
    public['prompt']=[block or {'type':'text','text':'合成公开题干'}]
    slot={'slot_id':'fixture-slot','template_slot_id':'fixture-template-question','kind':'short_answer',
          'score_x100':100,'section_id':'fixture-section','order':1}
    public.update(template_slot_id=slot['template_slot_id'],section_id=slot['section_id'],order=1)
    job={'spec_snapshot':{'confirmed_template':{'structure_version':1},'total_score_x100':100,
                        'sections':[{'count':1,'total_score_x100':100}]},
         'plan_snapshot':{'slots':[slot]}}
    rows=[{'slot_id':slot['slot_id'],'candidate':{'public':public,
           'private':{'answers':[{'local_question_id':public['local_id'],'answer_kind':'free_text',
               'correct_option_ids':[],'accepted_answers':[],
               'solution':[{'type':'text','text':'PRIVATE_SENTINEL_NOT_FOR_STUDENT'}],
               'rubric':[{'id':'fixture-rubric','description':'合成接口评分项','score_x100':100,
                          'acceptable_variants':[]}]}]}}}]
    structure={'sections':[{'questions':[{'id':'fixture-question','number_label':'1.'}]}]}
    record={'status':'DRAFT','version':1,'structure_version':1,'layout_hash':'fixture-only-not-a-lock',
            'source_sha256':'fixture-source-hash','question_bindings':[{
                'question_ref':'fixture-region','template_slot_id':slot['template_slot_id'],
                'structure_question_id':'fixture-question'}]}
    return job,rows,record,structure
