"""Explicit standard-layout choice creates a new revision, never a silent fallback."""
import copy
import json
from services.workbench.repository import WorkbenchConflict
from .layout_profile import build_layout_preferences


class DraftStandardLayoutMixin:
    def select_standard_layout(self, sid, version, key):
        command = 'draft-standard-layout:' + sid + ':' + key
        request_hash = self.hash([sid,version,'standard_draft_v1'])
        with self.psycopg.connect(self.dsn) as conn, conn.transaction():
            self._lock(conn,sid)
            if self._prior(conn,sid,command,request_hash):
                return
            row=self._session(conn,sid,lock=True)
            if row[1]!=version:
                raise WorkbenchConflict('会话已变化，请刷新后选择版式')
            self._assert_idle(conn,row[2])
            spec,content_rev,_=self._draft(conn,sid,lock=True)
            if (spec.get('paper_delivery') or {}).get('mode') == 'combined':
                raise ValueError('题卡合一需要沿用上传参考卷版式；修改模式请返回第一步生成新初稿')
            if not content_rev:
                raise ValueError('请先生成内容初稿')
            preferences=build_layout_preferences({},standard_selected=True)
            mapping={'preferences':preferences,'source':None,'compiled':None}
            revisions=conn.execute('SELECT COALESCE(MAX(layout_revision),0)+1,COALESCE(MAX(revision),0)+1 '
                'FROM draft_first_layout_bindings WHERE session_id=%s',(sid,)).fetchone()
            fingerprint=self.hash({'mapping':mapping,'content_revision':content_rev,'layout_revision':revisions[0]})
            conn.execute('INSERT INTO draft_first_layout_bindings(session_id,revision,layout_revision,content_revision,'
                'structure_version,template_hashes,strategy,mapping,check_result,render_assets,binding_hash) '
                'VALUES (%s,%s,%s,%s,1,%s::jsonb,%s,%s::jsonb,%s,%s::jsonb,%s)',
                (sid,revisions[1],revisions[0],content_rev,'{}','standard_draft_v1',
                 json.dumps(mapping,ensure_ascii=False),'PASS','[]',fingerprint))
            conn.execute('UPDATE draft_first_sessions SET layout_revision=%s,binding_revision=%s WHERE session_id=%s',
                         (revisions[0],revisions[1],sid))
            self._invalidate(conn,sid)
            state=copy.deepcopy(row[2]);state['draft_first']={**state.get('draft_first',{}),
                'status':'EDITABLE_DRAFT','confirmation_id':None}
            state['task']=None  # The explicit new choice supersedes a terminal task view, not its history.
            self._save_state(conn,sid,state)
            self._command(conn,command,sid,version,request_hash,{'layout_revision':revisions[0]})
