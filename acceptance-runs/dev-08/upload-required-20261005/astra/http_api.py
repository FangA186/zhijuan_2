"""Isolated HTTP helper: no planning or generation task admission permitted."""
import json
import urllib.error
import urllib.request

BASE='http://127.0.0.1:8018/v1/exams'
OPENER=urllib.request.build_opener(urllib.request.ProxyHandler({}))


def call(method,path,value=None,etag=None,key=None):
    if method=='POST' and ('planning-jobs' in path or 'generation-jobs' in path):
        raise RuntimeError('This acceptance round forbids model task admission')
    headers={'Content-Type':'application/json'}
    if etag is not None:
        headers['If-Match']=etag
    if key is not None:
        headers['Idempotency-Key']=key
    request=urllib.request.Request(BASE+path,method=method,headers=headers,
        data=json.dumps(value,ensure_ascii=False).encode() if value is not None else None)
    try:
        response=OPENER.open(request,timeout=60)
    except urllib.error.HTTPError as error:
        response=error
    with response:
        data=response.read()
        body=json.loads(data) if 'application/json' in response.headers.get('Content-Type','') else data
        return response.status,response.headers.get('ETag'),body
