"""Tests for Stage 1-2 AI Word Typesetting: keepNext fix, 8 tools, stdio MCP & live DSH sandbox mount."""
from io import BytesIO
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import time
import unittest

from docx import Document

from services.agent_runtime.dsh.bounded_client import BoundedDshClient
from services.agent_runtime.dsh.tool_policy import prepare_tool_policy
from services.draft_first.docx_helpers import as_bytes, bookmarked_paragraph
from services.draft_first.render_student import student_docx
from services.word_layout_agent.block_map import build_block_map, frozen_block_hashes
from services.word_layout_agent.tools_ops import WordLayoutSession


def sample_content():
    return {
        'schema_version': 1, 'mode': 'draft_first_v1', 'revision': 1,
        'title': '四年级语文测试卷', 'status': 'EDITABLE_DRAFT', 'completeness_issues': [],
        'nodes': [
            {'node_id': 's1', 'kind': 'section', 'parent_id': None, 'order': 1, 'number_label': '一、', 'text': '识字写字', 'asset': None, 'source_refs': []},
            {'node_id': 'q1', 'kind': 'question', 'parent_id': 's1', 'order': 1, 'number_label': '1.', 'text': '看拼音写词语（    ）。', 'asset': None, 'source_refs': []},
            {'node_id': 'q2', 'kind': 'question', 'parent_id': 's1', 'order': 2, 'number_label': '2.', 'text': '按要求完成下列各题：', 'asset': None, 'source_refs': []},
            {'node_id': 'sq1', 'kind': 'subquestion', 'parent_id': 'q2', 'order': 1, 'number_label': '(1)', 'text': '写出近义词（   ）。', 'asset': None, 'source_refs': []},
        ],
    }


def make_sample_docx(content):
    doc = Document()
    doc.add_paragraph(content['title'])
    for node in content['nodes']:
        p = bookmarked_paragraph(doc, node, f"{node['number_label']}{node['text']}")
        if node['node_id'] == 'q1':
            p.paragraph_format.keep_with_next = True
    frozen = doc.add_paragraph('三、阅读理解（保留原模板）')
    frozen.runs[0].bold = True
    return as_bytes(doc)


def stage_workspace(td, content, docx_bytes):
    ws = Path(td)
    (ws / 'source.docx').write_bytes(docx_bytes)
    (ws / 'working.docx').write_bytes(docx_bytes)
    bmap = build_block_map(docx_bytes, content)
    fids = [b['block_id'] for b in bmap['blocks'] if b['zone'] == 'FROZEN_TEMPLATE']
    fhash = frozen_block_hashes(docx_bytes, fids)
    (ws / 'manifest.json').write_text(json.dumps({
        'source_docx': 'source.docx', 'working_docx': 'working.docx',
        'content': content, 'scoring': None, 'preserved_images': 0,
        'frozen_ids': fids, 'frozen_hashes': fhash,
    }, ensure_ascii=False), encoding='utf-8')
    return bmap, fids


class WordLayoutMcpTests(unittest.TestCase):
    def test_keep_next_only_on_parent_questions_not_leaf_nodes(self):
        content = sample_content()
        raw = student_docx(content, {'duration_minutes': 90}, None, {}, None, confirmed=False)
        doc = Document(BytesIO(raw))
        by_text = {p.text: p for p in doc.paragraphs}
        q1 = next(p for t, p in by_text.items() if '看拼音写词语' in t)
        q2 = next(p for t, p in by_text.items() if '按要求完成下列各题' in t)
        sq1 = next(p for t, p in by_text.items() if '写出近义词' in t)
        self.assertFalse(bool(q1.paragraph_format.keep_with_next))
        self.assertTrue(bool(q2.paragraph_format.keep_with_next))
        self.assertFalse(bool(sq1.paragraph_format.keep_with_next))

    def test_numbering_dedup_and_template_flow_tag_isolation(self):
        from services.draft_first.score_placement import assemble_inplace_text
        from services.draft_first.word_inplace.preview_v2.styles import PPR_ORDER, _replace
        from lxml import etree as ET
        self.assertEqual(assemble_inplace_text('1', 'question', '1. 请根据语境写词语。', '', None), '1. 请根据语境写词语。')
        self.assertEqual(assemble_inplace_text('(1)', 'subquestion', '（1）写出近义词。', '', None), '(1) 写出近义词。')
        target = ET.fromstring('<w:pPr xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"/>')
        donor = '<w:pPr xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"><w:keepNext/><w:pageBreakBefore/><w:jc w:val="left"/></w:pPr>'
        _replace(target, donor, PPR_ORDER)
        tags = {el.tag.rsplit('}', 1)[-1] for el in target}
        self.assertIn('jc', tags)
        self.assertNotIn('keepNext', tags)
        self.assertNotIn('pageBreakBefore', tags)

    def test_word_layout_tools_and_frozen_guard_and_commit_gate(self):
        content = sample_content()
        raw = make_sample_docx(content)
        with tempfile.TemporaryDirectory() as td:
            bmap, fids = stage_workspace(td, content, raw)
            self.assertEqual(len(fids), 1)
            session = WordLayoutSession(td)
            gen_ids = [b['block_id'] for b in bmap['blocks'] if b['zone'] == 'GENERATED_NODE']
            with self.assertRaisesRegex(ValueError, 'FROZEN_TEMPLATE'):
                session.update_paragraph_layout(fids, font_size_pt=12)
            res = session.update_flow_and_breaks([gen_ids[1]], keep_next=False)
            self.assertEqual(res['updated_blocks'], [gen_ids[1]])
            session.copy_style_from_block(fids[0], [gen_ids[0]], properties=['bold'])
            session.update_paragraph_layout([gen_ids[1]], space_after_pt=6, line_spacing=1.25)
            ans = session.adjust_answer_spaces([gen_ids[1]], bracket_width_chars=6)
            self.assertEqual(ans['updated_blocks'], [gen_ids[1]])
            commit = session.commit_layout_candidate('解除叶节点 keepNext 并加宽填空括号')
            self.assertTrue(commit['committed'], commit)
            self.assertTrue((Path(td) / 'committed.docx').is_file())
            after = session.inspect_document_map(block_ids=[gen_ids[1]])['blocks'][0]
            self.assertFalse(after['keep_next'])
            self.assertIn('（\u3000\u3000\u3000\u3000\u3000\u3000）', after['text_preview'])

    def test_stdio_mcp_server_protocol_roundtrip(self):
        content = sample_content()
        raw = make_sample_docx(content)
        with tempfile.TemporaryDirectory() as td:
            stage_workspace(td, content, raw)
            proc = subprocess.Popen(
                [sys.executable, '-m', 'services.word_layout_agent.mcp_server', '--workspace', td],
                stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True,
            )
            try:
                for msg in (
                    {'jsonrpc': '2.0', 'id': 1, 'method': 'initialize', 'params': {'protocolVersion': '2024-11-05'}},
                    {'jsonrpc': '2.0', 'method': 'notifications/initialized'},
                    {'jsonrpc': '2.0', 'id': 2, 'method': 'tools/list'},
                    {'jsonrpc': '2.0', 'id': 3, 'method': 'tools/call', 'params': {'name': 'inspect_document_map', 'arguments': {'scope': 'GENERATED_NODE'}}},
                ):
                    proc.stdin.write(json.dumps(msg) + '\n')
                proc.stdin.flush()
                r1 = json.loads(proc.stdout.readline())
                r2 = json.loads(proc.stdout.readline())
                r3 = json.loads(proc.stdout.readline())
                self.assertEqual(r1['result']['serverInfo']['name'], 'word_layout')
                self.assertEqual(len(r2['result']['tools']), 8)
                self.assertFalse(r3['result']['isError'])
                body = json.loads(r3['result']['content'][0]['text'])
                self.assertEqual(body['block_count'], 4)
            finally:
                for stream in (proc.stdin, proc.stdout, proc.stderr):
                    if stream:
                        stream.close()
                proc.terminate()
                proc.wait(timeout=5)

    def test_dsh_live_mounts_word_layout_mcp_server_inside_sandbox(self):
        if sys.platform != 'darwin' or not shutil.which('sandbox-exec'):
            self.skipTest('macOS sandbox-exec only')
        content = sample_content()
        raw = make_sample_docx(content)
        with tempfile.TemporaryDirectory(prefix='wl-dsh-test-') as td:
            ws, home = Path(td) / 'ws', Path(td) / 'home'
            ws.mkdir()
            stage_workspace(ws, content, raw)
            prepare_tool_policy(home, 'word_layout_editor', ws, externally_confined=True, model_id='gpt-6-astra')
            client = BoundedDshClient(
                str(home), deadline=time.time() + 20, cwd=str(ws),
                provider='deepseek-official', model='gpt-6-astra',
                base_url='http://127.0.0.1:1', api_key='dummy-no-call',
            )
            client.allow_repo_python_mcp = True
            try:
                client.start()
                init = client.initialize()
                self.assertEqual(init['serverInfo']['name'], 'deepseek-harness-sdk-runtime')
            finally:
                client.shutdown()


if __name__ == '__main__':
    unittest.main()
