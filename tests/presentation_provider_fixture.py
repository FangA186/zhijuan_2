"""Scripted local Anthropic SSE peer for the opt-in PPT Master transport test."""
import json
import shlex
from http.server import BaseHTTPRequestHandler
from services.presentations import package

commands=[]
def sample_command():
    py,sk=map(lambda p:shlex.quote(str(p)), (package.PYTHON, package.SKILL))
    code="""from pathlib import Path
p=Path('deck/svg_output');p.mkdir(parents=True,exist_ok=True)
for i,t in enumerate(['科学课件','月相变化'],1):
    (p/f'{i:02d}_page.svg').write_text(f'<svg xmlns="http://www.w3.org/2000/svg" width="1280" height="720" viewBox="0 0 1280 720"><rect width="1280" height="720" fill="#FFFFFF"/><g id="title"><text x="72" y="160" font-family="Arial" font-size="48" fill="#202722">{t}</text></g></svg>',encoding='utf-8')
"""
    return (f'{py} {sk}/scripts/attribution_guard.py && cat {sk}/SKILL.md >/dev/null && '
            f'{py} -c {shlex.quote(code)} && '
            f'{py} {sk}/scripts/svg_quality_checker.py deck --quick-generate --canonical-authoring --stage final --json >quality.log && '
            f'{py} {sk}/scripts/svg_to_pptx.py deck --quick-generate --no-notes -o "$PWD/result.pptx" >export.log && echo QA_EXPORT_OK')


class Stub(BaseHTTPRequestHandler):
    def log_message(self,*args):pass
    def do_POST(self):
        data=json.loads(self.rfile.read(int(self.headers['Content-Length'])))
        names={t['name']:t for t in data.get('tools',[])}
        messages=data.get('messages',[])
        prev=any('tool_result' in str(m.get('content',[])) for m in messages)
        tools=not prev and not commands and 'bash' in names
        events=[]
        def add(kind,**kw):events.append((kind,{'type':kind,**kw}))
        add('message_start',message={'id':'msg_test','type':'message','role':'assistant','model':'offline-fixture','content':[],'stop_reason':None,'stop_sequence':None,'usage':{'input_tokens':10,'output_tokens':0}})
        if tools:
            args={'description':'Build two editable slides with PPT Master','command':sample_command(),'timeoutMs':30000}
            add('content_block_start',index=0,content_block={'type':'tool_use','id':'tool_1','name':'bash','input':{}})
            add('content_block_delta',index=0,delta={'type':'input_json_delta','partial_json':json.dumps(args)})
        else:
            add('content_block_start',index=0,content_block={'type':'text','text':''})
            add('content_block_delta',index=0,delta={'type':'text_delta','text':'Fixture complete.'})
        commands.append(1)
        add('content_block_stop',index=0)
        add('message_delta',delta={'stop_reason':'tool_use' if tools else 'end_turn','stop_sequence':None},usage={'output_tokens':9})
        add('message_stop')
        raw=''.join(f'event: {k}\ndata: {json.dumps(v)}\n\n' for k,v in events).encode()
        self.send_response(200);self.send_header('Content-Type','text/event-stream');self.send_header('Content-Length',str(len(raw)));self.end_headers();self.wfile.write(raw)
