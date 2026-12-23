"""Listas públicas que el HTML del club carga después de pintar la portada.

Solo lecturas GET referenciadas de manera literal. Nunca ejecutar JavaScript.
"""
import json,re
from urllib.parse import urlsplit
import charlas,descubrir,estilos,indices_web

PATH=r'(?:events|eventos|talks|charlas|talleres|workshops)'
SCRIPT=re.compile(r'/(?:[a-zA-Z0-9_-]+/){0,4}'+PATH+r'(?:\.min)?\.js')
API=re.compile(r'''fetch\(\s*["'](/(?:api/)?'''+PATH+r'''(?:\.json)?)["']\s*\)''')
BASE=re.compile(r'''const\s+(\w{1,40})\s*=\s*(?:window\.\w+\s*\|\|\s*)?["'](/api(?:/v\d+)?)["']\s*;''')


def setup(c):
    c.execute("""CREATE TABLE IF NOT EXISTS public_calendars(
        channel TEXT REFERENCES organization_channels(id) ON DELETE CASCADE,
        url TEXT,script TEXT,anchor TEXT,request TEXT,seen TEXT,
        checked TEXT,entries INTEGER,details INTEGER,PRIMARY KEY(channel,url))""")


def references(text):
    for match in API.finditer(text):
        yield match[1],match[0]
    for base in BASE.finditer(text):
        call=re.compile(r'fetch\(\s*' + chr(96) + r'\$\{'+re.escape(base[1])+r'\}(/'+PATH+r')'+chr(96)+r'\s*\)')
        for match in call.finditer(text):
            yield base[2]+match[1],base[0]+'\n'+match[0]


def discover(c,src,doc):
    from student import each,now
    root=src['url']
    host=charlas.domain(root)
    if (host in indices_web.SOCIAL|charlas.PLATFORMS or not host or urlsplit(root).path.strip('/')
            or host!=charlas.domain(doc[0]) or urlsplit(doc[0]).path.strip('/')
            or indices_web.campus.institutional(root,src.get('source_url'))):return
    page=doc[2]
    sections=page.select('[id]')
    if not any(re.fullmatch(PATH,node['id'],re.I) for node in sections):return
    scripts={}
    for tag in page.select('script[src]'):
        url=descubrir.public_url(tag['src'],doc[0])
        if (url and indices_web.scoped(doc[0],url) and SCRIPT.fullmatch(urlsplit(url).path)
                and urlsplit(url).netloc==urlsplit(doc[0]).netloc):
            scripts[url]=dict(url=url,adapter='calendar_script',anchor=tag['src'])
    if not scripts:return
    def parse(c,child,document):
        url,body,_=document
        if url!=child['url'] or len(body)>300000:raise ValueError('Script fuera de alcance')
        for path,quote in references(body.decode('utf-8')):
            target=descubrir.public_url(path,url)
            if not target or not indices_web.scoped(root,target):continue
            c.execute("""INSERT INTO public_calendars(channel,url,script,anchor,request,seen)
                VALUES(?,?,?,?,?,?) ON CONFLICT(channel,url) DO UPDATE SET script=excluded.script,
                anchor=excluded.anchor,request=excluded.request,seen=excluded.seen""",
                (src['id'],target,url,child['anchor'],quote,now()))
    each(c,list(scripts.values())[:2],parse,nested=True)


def scan(c,sources,queue):
    from student import each,now,hold
    homes={s['id']:s for s in sources if s['kind']=='website'}
    selected=[]
    for cid,url in c.execute("""SELECT f.channel,f.url FROM public_calendars f
             JOIN organization_channels ch ON f.channel=ch.id WHERE ch.enabled AND ch.verified_at IS NOT NULL
             AND datetime(f.seen)>=datetime('now','-7 days') ORDER BY f.checked,f.url"""):
        if cid not in homes or not indices_web.scoped(homes[cid]['url'],url):continue
        selected.append(dict(url=url,adapter='public_calendar',channel=cid))
        if len(selected)>=20:break

    def parse(c,src,doc):
        url,raw,_=doc
        if url!=src['url']:raise ValueError('Agenda fuera de alcance')
        rows=json.loads(raw)
        if isinstance(rows,dict):
            keys=[key for key in ('events','workshops','talks','data','items') if isinstance(rows.get(key),list)]
            if len(keys)==1:rows=rows[keys[0]]
        if not isinstance(rows,list) or len(rows)>1000 or not all(isinstance(r,dict) for r in rows):
            raise ValueError('Listado no reconocido')
        home=homes[src['channel']]
        details=set()
        for row in rows:
            title=row.get('title') or row.get('name')
            if not isinstance(title,str) or not 4<=len(title)<=180:continue
            day=descubrir.iso_day(next((row[k] for k in ('startDate','event_date','workshop_date','date')
                                         if isinstance(row.get(k),str)),''))
            if day and day<str(descubrir.today()):continue
            link=descubrir.public_url(row.get('url') or row.get('permalink'),home['url'])
            if (not link or not indices_web.scoped(home['url'],link) or not urlsplit(link).path.strip('/')
                    or urlsplit(link).path.startswith('/api/')):
                if day and charlas.TALK.search(title):
                    hold(c,'event',url,'calendar_without_detail',dict(channel=home['id'],name=title,start=day))
                continue
            details.add(link)
            # La lista es una pista. Exigir de nuevo la evidencia de la ficha y su organizador.
            queue(dict(home,_listing=url,_upcoming=day),link)
        c.execute('UPDATE public_calendars SET checked=?,entries=?,details=? WHERE channel=? AND url=?',
                  (now(),len(rows),len(details),home['id'],url))
    if selected:each(c,selected,parse)


def metrics(c):
    stats=c.execute("""SELECT count(*),sum(CASE WHEN m.failures>0 THEN 1 ELSE 0 END),
        sum(CASE WHEN m.failures=0 AND f.entries=0 THEN 1 ELSE 0 END),
        sum(CASE WHEN m.failures=0 THEN f.details ELSE 0 END)
        FROM public_calendars f JOIN organization_channels ch ON f.channel=ch.id
        LEFT JOIN monitored m ON f.url=m.url
        WHERE datetime(f.seen)>=datetime('now','-7 days') AND ch.enabled""").fetchone()
    return dict(zip(('descubiertas','fallidas','vacias','enlaces'),(n or 0 for n in stats)))
