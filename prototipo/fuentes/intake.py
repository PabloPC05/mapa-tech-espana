"""Entrada limitada. Ninguna descarga se ejecuta en el servidor HTTP."""
from contextlib import closing
from datetime import datetime,timezone
import json,re,sqlite3,time,threading,os
import hygiene,submit

limits={}
mutex=threading.Lock()

def receive(handler):
    if handler.path not in ('/api/submit','/api/confirm'):return 404
    port=handler.server.server_port
    allowed={f'http://{name}:{port}' for name in ('localhost','127.0.0.1')}
    base=os.getenv('OSIX_PUBLIC_URL','').rstrip('/')
    if re.fullmatch(r'https://[\w.-]+(:\d+)?',base):allowed.add(base)
    if handler.headers.get('Origin') not in allowed:return 403
    if handler.headers.get_content_type()!='application/json':return 415
    try:
        size=int(handler.headers.get('Content-Length','0'))
        if not 0<size<=4096:return 413
        handler.connection.settimeout(6)
        body=json.loads(handler.rfile.read(size))
        if not isinstance(body,dict):return 400
        client=handler.client_address[0]
        with mutex:
            now=time.monotonic()
            for ip in list(limits):
                if limits[ip][0]<now-60:del limits[ip]
            entry=limits.setdefault(client,[now,0])
            entry[1]+=1
            if entry[1]>8:return 429
        with closing(sqlite3.connect(submit.DATABASE,timeout=2)) as c:
            c.execute('PRAGMA foreign_keys=ON')
            c.execute('BEGIN IMMEDIATE')
            if handler.path=='/api/confirm':
                if not hygiene.confirm(c,body.get('token'),datetime.now(timezone.utc).isoformat()):return 410
                c.commit()
                return 204
            ident=submit.enqueue(c,body.get('url'),body.get('kind','auto'))
            c.commit()
        handler.send_response(202)
        handler.send_header('Content-Type','application/json')
        result=json.dumps({'id':ident}).encode()
        handler.send_header('Content-Length',str(len(result)))
        handler.end_headers()
        handler.wfile.write(result)
        return None
    except (ValueError,TypeError,OSError,RecursionError):return 400
    except sqlite3.Error:return 503
