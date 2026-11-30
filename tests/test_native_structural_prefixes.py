"""Finite trusted structural labels; source prose is never admitted as a prefix."""
from io import BytesIO
import unittest
from docx import Document
from services.reference_layout.native_numbering_roles import compile_numbering_role, render_numbering_role, check_generated_numbering
from services.reference_layout.native_printed_labels import identity
from services.reference_layout.native_manifest import compile_native_manifest
from services.reference_layout.native_render import render_native_public
from services.reference_layout.native_semantics_public import public_semantics
from tests.test_native_public_renderer import source, question


class StructuralPrefixTests(unittest.TestCase):
    def test_fullwidth_main_delimiter_accepts_digit_body_while_ascii_decimal_is_body(self):
        questions={'q':{'number_label':'1'}}
        for prefix in ('1．','1、'):
            role=compile_numbering_role(prefix+'2024年旧题','q',questions)
            self.assertEqual(role['source_prefix'],prefix)
            self.assertEqual(render_numbering_role(prefix+'2024年旧题','2025年新题',role),prefix+'2025年新题')
        self.assertIsNone(compile_numbering_role('1.2024年','q',questions))
        role=compile_numbering_role('1．旧题','q',questions)
        self.assertEqual(check_generated_numbering('1.2+3',role),'1.2+3')

    def test_only_two_exact_structural_markers_preserve_source_marker_and_subquestion(self):
        for marker,n in [('【分析与总结】',5),('【反思与交流】',6)]:
            text=marker+f'({n})OLD_PRIVATE'
            role=compile_numbering_role(text,'q',{'q':{'number_label':f'({n})'}})
            self.assertEqual(role['source_prefix'],marker+f'({n})')
            self.assertEqual(render_numbering_role(text,'新公开正文',role),marker+f'({n})新公开正文')
            self.assertEqual(check_generated_numbering(f'({n})新正文',role),'新正文')
            self.assertEqual(check_generated_numbering(marker+f'({n})新正文',role),'新正文')
            self.assertNotIn('OLD_PRIVATE',role['source_prefix'])
        self.assertIsNone(compile_numbering_role('【任意私有源题文】(5)旧文','q',{'q':{'number_label':'(5)'}}))
        role=compile_numbering_role('【分析与总结】(5)旧题','q',{'q':{'number_label':'(5)'}})
        for bad in ['【反思与交流】(5)错标记','【任意私有源题文】(5)正文','(6)错编号']:
            with self.assertRaisesRegex(ValueError,'CONFLICT'):check_generated_numbering(bad,role)
        with self.assertRaises(ValueError):
            check_generated_numbering('新正文',{**role,'source_prefix':'【私有答案】(5)'})

    def test_project_one_to_ten_are_finite_exact_source_proven_numbering(self):
        for numeral in '一二三四五六七八九十':
            label='项目'+numeral; original='【'+label+'】旧探究'
            role=compile_numbering_role(original,'q',{'q':{'number_label':label}})
            self.assertEqual(role['role'],'project')
            self.assertEqual(identity(label),('project',numeral))
            self.assertEqual(render_numbering_role(original,'新公开探究',role),'【'+label+'】新公开探究')
            public_semantics({'role':'question_stem','max_characters':20,'printed_label':label,'numbering_role':role})
        role=compile_numbering_role('【项目四】旧探究','q',{'q':{'number_label':'项目四'}})
        self.assertEqual(check_generated_numbering('【项目四】新正文',role),'新正文')
        for bad in ('【项目五】错项目','【项目四】(1)双编号','【项目四】'):
            with self.assertRaises(ValueError):check_generated_numbering(bad,role)
        for label in ('项目十一','项目零','【项目四','项目四】','【私有项目四】'):
            self.assertIsNone(identity(label))
        with self.assertRaises(ValueError):check_generated_numbering('正文',{**role,'source_prefix':'【项目四】私有源字'})

    def test_actual_renderer_preserves_only_fixed_markers_then_replaces_private_prose(self):
        texts=['1．2024年OLD_PRIVATE','【分析与总结】(5)OLD_PRIVATE',
               '【反思与交流】(6)OLD_PRIVATE','【项目四】OLD_PRIVATE']
        labels=['1','(5)','(6)','项目四']
        structure={'sections':[{'questions':[{'id':f'q{i}','number_label':label} for i,label in enumerate(labels)]}]}
        raw=source(*texts); bindings=[{'paragraph_id':f'xml-p{i+1}','action':'replace','selectors':[f'q{i}/prompt/0']}
                                    for i in range(4)]
        manifest=compile_native_manifest(raw,structure,bindings)
        roles={f'q{i}/prompt/0':compile_numbering_role(text,f'q{i}',{f'q{i}':{'number_label':labels[i]}})
               for i,text in enumerate(texts)}
        public=[]
        for i in range(4):
            node=question();node['local_id']=f'q{i}';node['prompt'][0]['text']='新公开';public.append(node)
        result=render_native_public(raw,structure,manifest,public,numbering_roles=roles)
        self.assertEqual([p.text for p in Document(BytesIO(result)).paragraphs],
                         ['1．新公开','【分析与总结】(5)新公开','【反思与交流】(6)新公开','【项目四】新公开'])

    def test_trusted_marker_is_literal_but_generated_emphasis_keeps_existing_semantics(self):
        from services.reference_layout.native_manifest import source_tree
        from services.reference_layout.native_model import NS
        from services.reference_layout.native_text import fill_paragraph
        raw=source('【分析与总结】(5)OLD_PRIVATE')
        structure={'sections':[{'questions':[{'id':'q','number_label':'(5)'}]}]}
        manifest=compile_native_manifest(raw,structure,[{'paragraph_id':'xml-p1','action':'replace','selectors':['q/prompt/0']}])
        role=compile_numbering_role('【分析与总结】(5)OLD_PRIVATE','q',{'q':{'number_label':'(5)'}})
        value=question();value['local_id']='q';value['prompt'][0]['text']='新【关键】正文'
        result=render_native_public(raw,structure,manifest,[value],numbering_roles={'q/prompt/0':role})
        _,ps=source_tree(result)
        self.assertEqual(Document(BytesIO(result)).paragraphs[0].text,'【分析与总结】(5)新关键正文')
        self.assertEqual(len(ps['xml-p1'].findall('.//w:em',NS)),1)
        for prefix in ('【私有答案】','【分析与总结】(5)OLD_PRIVATE',None):
            _,p=source_tree(source('original'))
            with self.assertRaises(ValueError):fill_paragraph(p['xml-p1'],['whatever'],literal_prefixes=[prefix])
