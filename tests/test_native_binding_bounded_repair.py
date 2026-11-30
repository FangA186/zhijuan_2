"""Empty-tail scope is source-proven and never permits collateral changes."""
from copy import deepcopy
from hashlib import sha256
from io import BytesIO
from unittest import TestCase
from unittest.mock import patch
from docx import Document
from services.workbench.native_binding_bounded_repair import derive_empty_part_scope, validate_scoped_repair

DIAGNOSTICS = 'services.workbench.native_binding_bounded_repair.binding_diagnostics'


def fixture():
    document = Document()
    document.add_paragraph('synthetic').add_run().add_tab()
    buffer = BytesIO(); document.save(buffer); source = buffer.getvalue()
    previous = {'source_sha256':sha256(source).hexdigest(),'student_section_id':None,
        'bindings':[{'paragraph_id':'xml-p1','action':'replace',
            'selectors':['q1/option/C/0','q1/option/C/1'],'images':[], 'answer_space_for':None}],
        'asset_semantics':[], 'component_roles':[
            {'selector':'q1/option/C/0','role':'option_text','label_owner_id':None},
            {'selector':'q1/option/C/1','role':'response_blank','label_owner_id':None}]}
    diagnostics = {'failures':[{'code':code,'paragraph_id':'xml-p1','part_index':1} for code in
        ('NATIVE_EMPTY_SOURCE_PART_HAS_PUBLIC_ATOM','NATIVE_SEMANTIC_RESPONSE_BLANK_SOURCE_INVALID')],
        'truncated':False}
    return source, previous, diagnostics


class BoundedRepairTests(TestCase):
    def scope(self, source, previous, diagnostics):
        with patch(DIAGNOSTICS, return_value=diagnostics):
            return derive_empty_part_scope(source, {}, previous)

    def test_exact_removal_only_and_no_mutation(self):
        source, old, diagnostics = fixture(); before = deepcopy(old)
        scope = self.scope(source,old,diagnostics)
        self.assertEqual(scope['allowed_parts'],[{'paragraph_id':'xml-p1','part_index':1,
            'removed_selector':'q1/option/C/1'}])
        new = deepcopy(old); new['bindings'][0]['selectors'][1] = None
        new['component_roles'].pop()
        validate_scoped_repair(new,old,scope)
        self.assertEqual(old,before)
        new['component_roles'].reverse()
        validate_scoped_repair(new,old,scope)
        for mutate in (
            lambda value:value.update(student_section_id='xml-p1'),
            lambda value:value['bindings'][0].update(action='exclude'),
            lambda value:value['bindings'][0].update(answer_space_for='q1'),
            lambda value:value['bindings'][0].update(images=[{'relationship_id':'rId1','selector':'q1/prompt/0'}]),
            lambda value:value['component_roles'][0].update(label_owner_id='q1'),
            lambda value:value.update(asset_semantics=[{'selector':'q1/prompt/0','kind':'diagram'}])):
            bad = deepcopy(new); mutate(bad)
            with self.assertRaisesRegex(ValueError,'SCOPE_VIOLATION'):
                validate_scoped_repair(bad,old,scope)
        with self.assertRaises(ValueError):validate_scoped_repair(old,old,scope)
        scope['allowed_parts'][0]['part_index'] = 0
        with self.assertRaises(ValueError):validate_scoped_repair(new,old,scope)

    def test_other_failure_truncation_non_tail_duplicate_and_nonblank_reject(self):
        source, old, diagnostics = fixture()
        for change in (
            lambda value:value['failures'].append({'code':'NATIVE_OTHER'}),
            lambda value:value.update(truncated=True)):
            bad=deepcopy(diagnostics);change(bad)
            self.assertIsNone(self.scope(source,old,bad))
        for change in (
            lambda value:value['bindings'][0]['selectors'].__setitem__(0,'q1/option/C/2'),
            lambda value:value['component_roles'].append(deepcopy(value['component_roles'][1])),
            lambda value:value['component_roles'][1].update(role='question_stem'),
            lambda value:value.update(source_sha256='stale')):
            bad=deepcopy(old);change(bad)
            self.assertIsNone(self.scope(source,bad,diagnostics))

    def test_zero_character_nodes_allowed_but_all_whitespace_rejected(self):
        from zipfile import ZipFile, ZIP_DEFLATED
        from lxml import etree as ET
        from services.reference_layout.native_model import q
        source, old, diagnostics = fixture()
        for text in ('', ' ', '\u00a0', '\u200b', '_'):
            buffer=BytesIO()
            with ZipFile(BytesIO(source)) as archive, ZipFile(buffer,'w',ZIP_DEFLATED) as output:
                for name in archive.namelist():
                    raw=archive.read(name)
                    if name=='word/document.xml':
                        root=ET.fromstring(raw);paragraph=root.find('.//'+q('body')+'/'+q('p'))
                        run=ET.SubElement(paragraph,q('r'));ET.SubElement(run,q('t')).text=text
                        ET.SubElement(run,q('t'))
                        raw=ET.tostring(root)
                    output.writestr(name,raw)
            changed=buffer.getvalue();old['source_sha256']=sha256(changed).hexdigest()
            result=self.scope(changed,old,diagnostics)
            if text == '':self.assertIsNotNone(result)
            else:self.assertIsNone(result)
