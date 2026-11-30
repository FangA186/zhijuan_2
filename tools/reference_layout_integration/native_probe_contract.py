"""Isolated adapter boundary: public questions plus explicit source-bound selectors."""
import hashlib
import io
import json
from pathlib import Path

import jsonschema
from PIL import Image

from services.reference_layout.native_contract import build_contract

ROOT = Path(__file__).resolve().parents[2]
PUBLIC_SCHEMA = json.loads((ROOT/'contracts/public-question.schema.json').read_text())


def digest(value):
    return hashlib.sha256(json.dumps(value,sort_keys=True,ensure_ascii=False).encode()).hexdigest()


def public_questions(projection):
    if not isinstance(projection,dict) or set(projection)!={'questions'}:
        raise ValueError('PUBLIC_PROJECTION_ONLY: no rows, private, teacher_answers or untyped fields')
    result={}
    def visit(question):
        identifier=question['local_id']
        if identifier in result:
            raise ValueError('DUPLICATE_PUBLIC_QUESTION')
        result[identifier]=question
        for child in question['children']:
            visit(child)
    for question in projection['questions']:
        jsonschema.Draft202012Validator(PUBLIC_SCHEMA).validate(question)
        visit(question)
    return result


def block_for(selector,questions):
    allowed={'question_id','block_index','option_id','cell','header'}
    if set(selector)-allowed:
        raise ValueError('UNKNOWN_SELECTOR_FIELD')
    if selector['question_id'] not in questions:
        raise ValueError('PUBLIC_QUESTION_MISSING')
    question=questions[selector['question_id']]
    blocks=question['prompt']
    if 'option_id' in selector:
        options=[item for item in question['options'] if item['id']==selector['option_id']]
        if len(options)!=1:
            raise ValueError('OPTION_BINDING_MISSING')
        blocks=options[0]['content']
    index=selector['block_index']
    if type(index) is not int or not 0<=index<len(blocks):
        raise ValueError('PUBLIC_BLOCK_MISSING')
    return blocks[index]


def selected_text(selector,questions):
    if {'cell','header'}<=set(selector):
        raise ValueError('TABLE_SELECTOR_AMBIGUOUS')
    block=block_for(selector,questions)
    if block['type']=='text' and not ({'cell','header'}&set(selector)):
        return block['text']
    if block['type']=='table' and 'cell' in selector:
        row,column=selector['cell']
        if any(type(value) is not int or value<0 for value in [row,column]):
            raise ValueError('TABLE_CELL_INDEX_INVALID')
        if row>=len(block['rows']) or column>=len(block['rows'][row]):
            raise ValueError('TABLE_CELL_MISSING')
        return block['rows'][row][column]
    if block['type']=='table' and 'header' in selector:
        index=selector['header']
        if type(index) is not int or not 0<=index<len(block['headers']):
            raise ValueError('TABLE_HEADER_INDEX_INVALID')
        return block['headers'][index]
    raise ValueError('PUBLIC_FRAGMENT_TYPE_UNSUPPORTED')


def bind_public(model,bindings,projection,asset_manifest):
    """No automatic semantic guessing: missing/unknown anchors always reject."""
    if set(bindings)!={'source_sha256','structure_digest','text','images'}:
        raise ValueError('BINDING_MANIFEST_SHAPE_INVALID')
    if bindings['source_sha256']!=model['source_sha256'] or bindings['structure_digest']!=digest(model):
        raise ValueError('SOURCE_STRUCTURE_BINDING_MISMATCH')
    questions=public_questions(projection)
    schema,_=build_contract(model)
    expected=set(schema['properties']['slots']['required'])
    if set(bindings['text'])!=expected:
        raise ValueError('NATIVE_SLOT_SET_MISMATCH')
    slots={identifier:[selected_text(item,questions) for item in items]
           for identifier,items in bindings['text'].items()}
    jsonschema.Draft202012Validator(schema['properties']['slots']).validate(slots)
    if set(bindings['images'])!=set(model['student_image_ids']):
        raise ValueError('NATIVE_IMAGE_SLOT_SET_MISMATCH')
    images,used={},set()
    for relationship,selector in bindings['images'].items():
        if set(selector)-{'question_id','block_index','option_id'}:
            raise ValueError('IMAGE_SELECTOR_INVALID')
        block=block_for(selector,questions)
        if block['type']!='asset':
            raise ValueError('PUBLIC_ASSET_REFERENCE_REQUIRED')
        identifier=block['asset_id']
        if identifier not in asset_manifest:
            raise ValueError('PUBLIC_ASSET_MISSING')
        asset=asset_manifest[identifier]
        if set(asset)!={'sha256','media_type','data'} or asset['media_type']!='image/png':
            raise ValueError('PUBLIC_PNG_ASSET_REQUIRED')
        raw=asset['data']
        if not isinstance(raw,bytes) or len(raw)>10*1024**2:
            raise ValueError('PUBLIC_ASSET_SIZE_INVALID')
        if hashlib.sha256(raw).hexdigest()!=asset['sha256'] or asset['sha256']!=identifier:
            raise ValueError('PUBLIC_ASSET_HASH_MISMATCH')
        with Image.open(io.BytesIO(raw)) as image:
            if image.format!='PNG':
                raise ValueError('PUBLIC_ASSET_FORMAT_INVALID')
            image.verify()
        images[relationship]=raw
        used.add(identifier)
    if used!=set(asset_manifest):
        raise ValueError('UNBOUND_PUBLIC_ASSET')
    referenced={item['question_id'] for values in bindings['text'].values() for item in values}
    referenced.update(item['question_id'] for item in bindings['images'].values())
    if referenced!=set(questions):
        raise ValueError('UNBOUND_PUBLIC_QUESTION')
    for identifier,question in questions.items():
        if question['answer_space_lines']:
            raise ValueError('ANSWER_SPACE_MAPPING_UNSUPPORTED')
        selectors=[item for values in bindings['text'].values() for item in values
                   if item['question_id']==identifier]
        selectors.extend(item for item in bindings['images'].values() if item['question_id']==identifier)
        covered={(item.get('option_id'),item['block_index']) for item in selectors}
        expected={(None,index) for index in range(len(question['prompt']))}
        expected.update((option['id'],index) for option in question['options']
                        for index in range(len(option['content'])))
        if covered!=expected:
            raise ValueError('UNBOUND_PUBLIC_BLOCK')
        block_groups=[(None,question['prompt'])]+[(option['id'],option['content']) for option in question['options']]
        for option_id,blocks in block_groups:
            for index,block in enumerate(blocks):
                if block['type']!='table':
                    continue
                selected=[item for item in selectors if item.get('option_id')==option_id and item['block_index']==index]
                cells={('cell',*item['cell']) if 'cell' in item else ('header',item['header']) for item in selected}
                expected_cells={('header',column) for column in range(len(block['headers']))}
                expected_cells.update(('cell',row,column) for row,values in enumerate(block['rows'])
                                      for column in range(len(values)))
                if cells!=expected_cells:
                    raise ValueError('UNBOUND_PUBLIC_TABLE_CELL')
    return slots,images
