"""Entrada limitada. Ninguna descarga se ejecuta en el servidor HTTP."""
from contextlib import closing
from datetime import datetime,timezone
from pathlib import Path
import secrets
import json,re,sqlite3,time,threading,os
from urllib.parse import urlsplit
import hygiene,submit

limits={}
mutex=threading.Lock()

def inbox(path):
    # La cola solo retiene propuestas y huellas durante una escritura larga del catálogo.
    file=Path(path).with_suffix('.inbox.sqlite3')
    fd=os.open(file,os.O_CREAT|os.O_RDWR|os.O_NOFOLLOW,0o600)
    os.close(fd)
    q=sqlite3.connect(file,timeout=2)
    q.execute("CREATE TABLE IF NOT EXISTS proposals(id TEXT PRIMARY KEY,url TEXT UNIQUE,kind TEXT)")
    q.execute("CREATE TABLE IF NOT EXISTS receipts(digest TEXT PRIMARY KEY,received TEXT)")
    return q


def flush(c):
    """El trabajador conserva el identificador original y puede repetir tras un corte."""
    path=c.execute('PRAGMA database_list').fetchone()[2]
    if not path or not Path(path).with_suffix('.inbox.sqlite3').exists():return
    if c.in_transaction:raise RuntimeError('Vaciar la cola fuera de una transacción de rastreo')
    with closing(inbox(path)) as q:
        q.execute('BEGIN IMMEDIATE')
        with c:
            for code,stamp in q.execute('SELECT digest,received FROM receipts'):
                hygiene.confirm_hash(c,code,stamp)
            c.executemany("INSERT OR IGNORE INTO submissions(id,url,kind,status) VALUES(?,?,?,'queued')",
                          q.execute('SELECT id,url,kind FROM proposals'))
        q.execute('DELETE FROM receipts')
        q.execute('DELETE FROM proposals')
        q.commit()


def accept(path,body):
    """No esperar a que finalice la descarga de un directorio para admitir una solicitud."""
    when=datetime.now(timezone.utc).isoformat()
    with closing(inbox(submit.DATABASE)) as q,closing(sqlite3.connect(submit.DATABASE,timeout=.15)) as c:
        q.execute('BEGIN IMMEDIATE')
        c.execute('PRAGMA foreign_keys=ON')
        try:
            c.execute('BEGIN IMMEDIATE')
            busy=False
        except sqlite3.OperationalError as exc:
            if getattr(exc,'sqlite_errorcode',None)!=sqlite3.SQLITE_BUSY:raise
            busy=True
        if path=='/api/confirm':
            token=body.get('token')
            if not isinstance(token,str) or not re.fullmatch('[a-zA-Z0-9_-]{40,60}',token):return None
            code=hygiene.digest(token)
            if q.execute('SELECT 1 FROM receipts WHERE digest=?',(code,)).fetchone():return None
            if busy:
                if not c.execute("""SELECT 1 FROM confirmations f JOIN startups s ON f.startup_id=s.id
                     WHERE f.token_hash=? AND f.consumed_at IS NULL AND s.status='active'
                     AND julianday(f.expires_at)>julianday(?)""",(code,when)).fetchone():return None
                q.execute('INSERT INTO receipts VALUES(?,?)',(code,when))
                q.commit()
            elif not hygiene.confirm_hash(c,code,when):return None
            c.commit()
            return True
        url=submit.validate(body.get('url'))
        kind=body.get('kind') if body.get('kind') is not None else 'auto'
        if kind not in ('organization','event','startup','auto'):raise ValueError('Tipo')
        pending=q.execute('SELECT id FROM proposals WHERE url=?',(url,)).fetchone()
        active=c.execute("SELECT id FROM submissions WHERE url=? AND status='queued'",(url,)).fetchone()
        if pending or active:return (pending or active)[0]
        if (q.execute("SELECT count(*) FROM proposals").fetchone()[0]+
                c.execute("SELECT count(*) FROM submissions WHERE status='queued'").fetchone()[0]>=100):
            raise ValueError('Cola llena')
        if busy:
            ident=secrets.token_urlsafe(20)
            q.execute('INSERT INTO proposals VALUES(?,?,?)',(ident,url,kind))
            q.commit()
        else:
            ident=submit.enqueue(c,url,kind)
            c.commit()
        return ident


def receive(handler):
    if handler.path not in ('/api/submit','/api/confirm'):return 404
    port=handler.server.server_port
    allowed={f'http://{name}:{port}' for name in ('localhost','127.0.0.1')}
    base=os.getenv('OSIX_PUBLIC_URL','').rstrip('/')
    if re.fullmatch(r'https://[\w.-]+(:\d+)?(?:/[^?#\\\s]*)?',base):
        allowed.add('https://'+urlsplit(base).netloc)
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
        ident=accept(handler.path,body)
        if handler.path=='/api/confirm':return 204 if ident else 410
        handler.send_response(202)
        handler.send_header('Content-Type','application/json')
        result=json.dumps({'id':ident}).encode()
        handler.send_header('Content-Length',str(len(result)))
        handler.end_headers()
        handler.wfile.write(result)
        return None
    except (ValueError,TypeError,OSError,RecursionError):return 400
    except sqlite3.Error:return 503
