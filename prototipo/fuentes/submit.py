"""Entrada de URL por CLI y HTTP. El trabajador descarga fuera de la petición."""
from contextlib import closing
from hashlib import sha256
from pathlib import Path
from urllib.parse import urlsplit
import argparse,json,re,secrets
import db,estilos,student,evidencia,descubrir

DATABASE=Path(__file__).resolve().parents[2]/'datos/agenda.sqlite3'
PER_DOMAIN=5
MAX_TEXT=18000


def validate(url):
    if not isinstance(url,str) or len(url)>1800 or re.search(r'[\s\\\x00-\x1f\x7f]',url):raise ValueError('URL')
    host=estilos.host(url)
    if '.' not in host or host.endswith(('.local','.internal','.localhost','.')) or not re.fullmatch(r'[a-z0-9.-]+\.[a-z]{2,63}',host):
        raise ValueError('Dominio')
    parts=urlsplit(url)
    if re.search(r'(?:token|secret|password|signature|api_key)=',parts.query,re.I):raise ValueError('URL privada')
    return parts._replace(fragment='').geturl()


def enqueue(c,url,kind):
    if kind not in ('organization','event','startup','auto'):raise ValueError('Tipo')
    url=validate(url)
    existing=c.execute("""SELECT id FROM submissions WHERE url=? AND kind=? AND status IN ('queued','quarantine')
                          ORDER BY created_at LIMIT 1""",(url,kind)).fetchone()
    if existing:return existing[0]
    if c.execute("SELECT count(*) FROM submissions WHERE status='queued'").fetchone()[0]>=100:raise ValueError('Cola llena')
    domain=estilos.host(url).removeprefix('www.')
    pending=c.execute("SELECT url FROM submissions WHERE status IN ('queued','quarantine')")
    if sum(estilos.host(r[0]).removeprefix('www.')==domain for r in pending)>=PER_DOMAIN:
        raise ValueError('Demasiadas altas pendientes para este dominio')
    ident=secrets.token_urlsafe(20)
    c.execute("INSERT INTO submissions(id,url,kind,status) VALUES(?,?,?,'queued')",(ident,url,kind))
    return ident


def draft(url,kind):
    from bs4 import BeautifulSoup
    validate(url)
    # estilos.fetch valida DNS, fija la IP pública en curl y revisa cada redirección.
    raw,final=estilos.fetch(url)
    validate(final)
    if not re.search(r'<(?:html|title|script|h1|main|body)\b',raw,re.I):raise ValueError('Se requiere HTML')
    soup=BeautifulSoup(raw,'html.parser')
    text=student.plain(soup)[:MAX_TEXT]
    title=soup.find('h1') or soup.title
    out=dict(source=final,sha256=sha256(text.encode()).hexdigest(),type=kind,fields={})
    if title and student.plain(title):
        name=student.plain(title)[:170]
        out['fields']['name']=dict(value=name,quote=name)
    for node in soup.select('script[type="application/ld+json"]'):
        try:items=list(descubrir.events(json.loads(node.string or '')))
        except ValueError:continue
        if kind in ('auto','event') and len(items)==1:
            out['type']='event'
            for field in ('name','startDate','endDate','eventStatus'):
                value=items[0].get(field)
                if isinstance(value,str) and len(value)<=170 and (not field.endswith('Date') or descubrir.iso_day(value)):
                    out['fields'][field]=dict(value=value,selector='Event.'+field)
            break
    if out['type']=='auto':
        if re.search('startup|start-up|spin-off',text,re.I):out['type']='startup'
        elif re.search('asociaci|student branch|club ',text,re.I):out['type']='organization'
        elif re.search('hackathon|meetup|taller|evento',text,re.I):out['type']='event'
    for field,pattern in [('university',r'(?:Universidad|Universitat|Universidade) [^|,.\n]{2,55}'),
                          ('audience',r'.{0,35}\b(?:estudiantes|alumnado|students)\b.{0,45}')]:
        match=re.search(pattern,text,re.I)
        if match:out['fields'][field]=dict(value=match[0],quote=match[0])
    if not out['fields'].get('name'):raise ValueError('Sin título')
    return out,text


def process(c,limit=5):
    quota={'remaining':1}
    rows=c.execute("SELECT * FROM submissions WHERE status='queued' ORDER BY created_at,rowid LIMIT ?",(limit,)).fetchall()
    for row in rows:
        try:
            data,text=draft(row['url'],row['kind'])
            if 'audience' not in data['fields']:data['scope']=evidencia.analyze(c,text,'scope',submission=quota)
            if data['type']=='event' and 'startDate' not in data['fields']:
                data['suggestions']=evidencia.analyze(c,text,'event',submission=quota)
            c.execute('INSERT OR IGNORE INTO documents VALUES(?,?)',(data['sha256'],text))
        except Exception as error:data=dict(source=row['url'],error=type(error).__name__)
        c.execute("UPDATE submissions SET status='quarantine',draft_json=? WHERE id=?",
                  (json.dumps(data,ensure_ascii=False),row['id']))
        c.commit()


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('url')
    parser.add_argument('--kind',default='auto')
    args=parser.parse_args()
    import actualizar
    with actualizar.lock(),closing(db.connect(DATABASE)) as c:
        student.setup(c)
        ident=enqueue(c,args.url,args.kind)
        c.commit()
        process(c,100)
        print(ident,c.execute('SELECT draft_json FROM submissions WHERE id=?',(ident,)).fetchone()[0])
