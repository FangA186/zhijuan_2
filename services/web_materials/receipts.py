"""Reserve one teacher action before the potentially billable request."""
import hashlib
import json
from services.workbench.repository import WorkbenchRepository
from .provider import ToolFailure

DAILY_LIMIT = 20


def command_id(sid, key):
    return f"web-material:{sid}:{key}"


def reserve(sid, key, operation, value):
    repo = WorkbenchRepository()
    digest = hashlib.sha256(json.dumps([operation, value], ensure_ascii=False).encode()).hexdigest()
    cid = command_id(sid, key)
    with repo.psycopg.connect(repo.dsn) as db:
        session = db.execute("SELECT version FROM workbench_sessions WHERE session_id=%s FOR UPDATE", (sid,)).fetchone()
        if not session:
            raise ToolFailure(404, "工作会话不存在")
        prior = db.execute("SELECT status,result FROM workbench_commands WHERE command_id=%s", (cid,)).fetchone()
        if prior:
            status, result = prior
            if result.get("hash") != digest:
                raise ToolFailure(409, "同一次操作不能更换搜索词或网址")
            if status == "APPLIED":
                return result
            raise ToolFailure(result.get("http_status", 409), result.get("message", "请求已登记，未重复调用"))
        count = db.execute("SELECT count(*) FROM workbench_commands WHERE session_id=%s AND "
                           "command_id LIKE 'web-material:%%' AND created_at >= now() - interval '24 hours'",
                           (sid,)).fetchone()[0]
        if count >= DAILY_LIMIT:
            raise ToolFailure(429, "本会话最近 24 小时已使用 20 次联网请求")
        receipt = {"hash": digest, "operation": operation}
        db.execute("INSERT INTO workbench_commands(command_id,session_id,target_version,status,result) "
                   "VALUES (%s,%s,%s,'PENDING',%s::jsonb)", (cid,sid,session[0],json.dumps(receipt)))


def finish(sid, key, status, result):
    repo = WorkbenchRepository()
    with repo.psycopg.connect(repo.dsn) as db:
        db.execute("UPDATE workbench_commands SET status=%s,result=result || %s::jsonb WHERE command_id=%s",
                   (status,json.dumps(result),command_id(sid,key)))


def selected(sid, key, index):
    repo = WorkbenchRepository()
    with repo.psycopg.connect(repo.dsn) as db:
        row = db.execute("SELECT result FROM workbench_commands WHERE command_id=%s AND status='APPLIED'",
                         (command_id(sid,key),)).fetchone()
    if not row or not 0 <= index < len(row[0].get("items", [])):
        raise ToolFailure(404, "未找到本会话已读取的资料")
    return row[0]["items"][index]
