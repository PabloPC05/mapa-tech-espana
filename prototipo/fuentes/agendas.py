"""Encontrar agendas desde el censo que acredita a cada asociación."""
import re
from urllib.parse import urlsplit,urldefrag

import charlas,descubrir,rastreo

HEADING=re.compile(r'(?:(?:pr[oó]ximos?|nuevas?|propers?) )?(?:agenda|eventos?(?: y talleres)?|actividades|events?|activitats|esdeveniments|calendari[oa]|charlas|xerrades|ekitaldiak|encontros)',re.I)
MEDIA=re.compile(r'\.(?:pdf|zip|jpe?g|png|svg|webp|ics|docx?)$',re.I)


def setup(c):
    c.execute("""CREATE TABLE IF NOT EXISTS discovered_agendas(
        directory TEXT NOT NULL, url TEXT NOT NULL, anchor TEXT NOT NULL, seen TEXT NOT NULL,
        PRIMARY KEY(directory,url))""")


def discover(c,src,doc):
    """Solo portadas enlazadas desde un directorio identificado y en su mismo sitio."""
    import campus_sources,listados
    from student import plain,now
    if src['adapter'] not in {*campus_sources.FACULTIES,*listados.REGISTERS,'council','uc3m','uma','upm'}:return
    url,_,page=doc
    if not page or charlas.domain(url)!=charlas.domain(src.get('url',url)):return
    found=set()
    for a in page.select('a[href]'):
        if not HEADING.fullmatch(plain(a)):continue
        link=descubrir.public_url(a['href'],url)
        if not link:continue
        link=urldefrag(link)[0]
        path=urlsplit(link).path
        if (not path.strip('/') or link.rstrip('/')==url.rstrip('/') or MEDIA.search(path)
                or charlas.domain(link)!=charlas.domain(url) or urlsplit(link).query):continue
        c.execute('INSERT OR REPLACE INTO discovered_agendas VALUES(?,?,?,?)',(src.get('url',url),link,str(a),now()))
        found.add(link)
        if len(found)==2:return


def scan(c,config):
    from student import each,plain
    import symposium
    roots={s['url'] for s in config['directories']}
    configured={s['url'] for s in config['watch']}
    sources={}
    for root,url in c.execute("""SELECT directory,url FROM discovered_agendas
            WHERE datetime(seen)>datetime('now','-15 days') ORDER BY url,directory"""):
        if root in roots and url not in configured:
            sources.setdefault(url,dict(url=url,_channel=root,adapter='discovered_index'))

    def parse(c,src,doc):
        url,_,page=doc
        if not page or charlas.domain(src.get('url',url))!=charlas.domain(url):raise ValueError('Agenda fuera de ámbito')
        pending={}
        for a in page.select('a[href]'):
            link=descubrir.public_url(a['href'],url)
            if not link:continue
            link=urldefrag(link)[0]
            path=urlsplit(link).path
            if (not path.strip('/') or MEDIA.search(path) or charlas.domain(link)!=charlas.domain(url)
                    or link.rstrip('/') in (url.rstrip('/'),src['_channel'].rstrip('/'))):continue
            label=plain(a)
            if not charlas.navigation(link,label) or HEADING.fullmatch(label):continue
            if re.search(r'/(?:category|tag|etiqueta|page|categoria|archive)/',path,re.I):continue
            topic=path.replace('-',' ')+' '+label
            score=-int(bool(charlas.AI.search(topic)))-int(bool(charlas.TALK.search(topic)))
            pending[link]=(score,dict(id=src['url'],url=link,adapter='discovered_detail',anchor=str(a)))
        def detail(c,child,doc):
            if doc[0]!=child['url']:raise ValueError('Cambio de destino')
            if not doc[2].select_one('script[type="application/ld+json"]'):return
            # La sede universitaria no acredita por sí sola el público.
            if not any('"Event"' in str(el) for el in doc[2].select('script[type="application/ld+json"]')):return
            symposium.detail(c,child,doc)
            from student import supplement
            for (ident,) in c.execute("SELECT id FROM events WHERE source_url=? AND status='active'",(doc[0],)):
                supplement(c,'event',ident,(url,child['anchor'],None),'listing',child['url'],child['anchor'])
        each(c,rastreo.batch(c,{url:pending},limit=4),detail,nested=True)
    each(c,list(sources.values()),parse)
