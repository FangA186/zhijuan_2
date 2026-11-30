"""Pure-Python JSON-RPC 2.0 stdio MCP server for constrained Word layout editing."""
import argparse
import json
import sys

from .tool_schemas import TOOL_DEFINITIONS
from .tools_ops import WordLayoutSession

PROTOCOL_VERSION = '2024-11-05'


def _dispatch_tool(session, name, args):
    args = args or {}
    if name == 'inspect_document_map':
        data = session.inspect_document_map(scope=args.get('scope'), block_ids=args.get('block_ids'))
        return [{'type': 'text', 'text': json.dumps(data, ensure_ascii=False)}]
    if name == 'render_preview_pages':
        data = session.render_preview_pages(pages=args.get('pages'))
        summary = {
            'page_count': data['page_count'],
            'columns': data['columns'],
            'warnings': data['warnings'],
            'pages': [
                {'page': p['page'], 'width': p['width'], 'height': p['height'], 'telemetry': p['telemetry']}
                for p in data['pages']
            ],
        }
        content = [{'type': 'text', 'text': json.dumps(summary, ensure_ascii=False)}]
        for page in data['pages']:
            content.append({'type': 'image', 'data': page['data_base64'], 'mimeType': page['media_type']})
        return content
    if name == 'copy_style_from_block':
        data = session.copy_style_from_block(
            args['source_block_id'], args['target_block_ids'], properties=args.get('properties')
        )
        return [{'type': 'text', 'text': json.dumps(data, ensure_ascii=False)}]
    if name == 'update_paragraph_layout':
        data = session.update_paragraph_layout(
            args['target_block_ids'],
            left_pt=args.get('left_pt'), first_line_pt=args.get('first_line_pt'),
            first_line_chars=args.get('first_line_chars'), space_before_pt=args.get('space_before_pt'),
            space_after_pt=args.get('space_after_pt'), line_spacing=args.get('line_spacing'),
            alignment=args.get('alignment'), font_size_pt=args.get('font_size_pt'), bold=args.get('bold'),
        )
        return [{'type': 'text', 'text': json.dumps(data, ensure_ascii=False)}]
    if name == 'update_flow_and_breaks':
        data = session.update_flow_and_breaks(
            args['target_block_ids'],
            keep_next=args.get('keep_next'), keep_lines=args.get('keep_lines'),
            page_break_before=args.get('page_break_before'),
            remove_column_breaks=bool(args.get('remove_column_breaks')),
        )
        return [{'type': 'text', 'text': json.dumps(data, ensure_ascii=False)}]
    if name == 'adjust_answer_spaces':
        data = session.adjust_answer_spaces(
            args['target_block_ids'],
            bracket_width_chars=args.get('bracket_width_chars'),
            line_height_pt=args.get('line_height_pt'),
        )
        return [{'type': 'text', 'text': json.dumps(data, ensure_ascii=False)}]
    if name == 'update_table_and_margin_box':
        data = session.update_table_and_margin_box(
            args['target_block_id'],
            col_widths_pct=args.get('col_widths_pct'), row_height_pt=args.get('row_height_pt'),
            anchor_offset_x_mm=args.get('anchor_offset_x_mm'),
            anchor_offset_y_mm=args.get('anchor_offset_y_mm'),
        )
        return [{'type': 'text', 'text': json.dumps(data, ensure_ascii=False)}]
    if name == 'commit_layout_candidate':
        data = session.commit_layout_candidate(summary=args.get('summary') or '')
        return [{'type': 'text', 'text': json.dumps(data, ensure_ascii=False)}]
    raise ValueError(f'未知工具：{name}')


def handle_message(session, msg):
    method = msg.get('method')
    req_id = msg.get('id')
    if method == 'notifications/initialized' or (req_id is None and str(method or '').startswith('notifications/')):
        return None
    if method == 'initialize':
        client_ver = (msg.get('params') or {}).get('protocolVersion') or PROTOCOL_VERSION
        return {
            'jsonrpc': '2.0', 'id': req_id,
            'result': {
                'protocolVersion': client_ver,
                'capabilities': {'tools': {'listChanged': False}},
                'serverInfo': {'name': 'word_layout', 'version': '1.0.0'},
            },
        }
    if method == 'ping':
        return {'jsonrpc': '2.0', 'id': req_id, 'result': {}}
    if method == 'tools/list':
        return {'jsonrpc': '2.0', 'id': req_id, 'result': {'tools': TOOL_DEFINITIONS}}
    if method == 'tools/call':
        params = msg.get('params') or {}
        try:
            content = _dispatch_tool(session, params.get('name'), params.get('arguments'))
            return {'jsonrpc': '2.0', 'id': req_id, 'result': {'content': content, 'isError': False}}
        except Exception as exc:
            return {
                'jsonrpc': '2.0', 'id': req_id,
                'result': {'content': [{'type': 'text', 'text': f'ERROR: {exc}'}], 'isError': True},
            }
    return {'jsonrpc': '2.0', 'id': req_id, 'error': {'code': -32601, 'message': f'Method not found: {method}'}}


def serve_stdio(workspace_dir):
    session = WordLayoutSession(workspace_dir)
    for raw_line in sys.stdin:
        line = raw_line.strip()
        if not line:
            continue
        try:
            msg = json.loads(line)
        except json.JSONDecodeError as exc:
            resp = {'jsonrpc': '2.0', 'id': None, 'error': {'code': -32700, 'message': str(exc)}}
            sys.stdout.write(json.dumps(resp, ensure_ascii=False) + '\n')
            sys.stdout.flush()
            continue
        resp = handle_message(session, msg)
        if resp is not None:
            sys.stdout.write(json.dumps(resp, ensure_ascii=False) + '\n')
            sys.stdout.flush()


def main(argv=None):
    parser = argparse.ArgumentParser(description='Word Layout MCP stdio server')
    parser.add_argument('--workspace', required=True)
    args = parser.parse_args(argv)
    serve_stdio(args.workspace)


if __name__ == '__main__':
    main()
