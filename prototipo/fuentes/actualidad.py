"""Noticias de canales universitarios y directorios de equipos estudiantiles."""
from datetime import timedelta
from email.utils import parsedate_to_datetime
from urllib.parse import urljoin
from defusedxml import ElementTree
import re
import estilos,descubrir

TOPIC=re.compile(r'DeustoSTART|Semana Deusto Emprende|talento emprendedor.+aulas|IMPACT SOCIAL CUP|BREAKER Impulsa|game jam|hackath[oó]n|programaci[oó]n|rob[oó]tica|startup|start-up|iGEM|proyectos.+premiad|emprendimiento universitario|ideaT UPV|premios ideas|demo day|semicon|formula student|jornadas de formación',re.I)
TECH=re.compile(r'rob[oó]tica|software libre|inteligencia artificial|ciberseguridad|cohetería|impresión 3d|espíritu emprendedor|computación cuántica|aeroespacial|aeronautical technologies|disciplinas de informática|motostudent|railway challenge',re.I)


def feed(c,src,raw,url):
    root=ElementTree.fromstring(raw)
    if root.tag!='rss' or root.find('channel') is None:raise ValueError('RSS no reconocido')
    security=src.get('section')=='student_security'
    links=[]
    for node in root.findall('./channel/item')[:80]:
        title=' '.join((node.findtext('title') or '').split())
        link=descubrir.public_url(node.findtext('link'),url)
        if not link or estilos.host(link)!=estilos.host(url) or not 8<len(title)<240:continue
        if security:
            # La noticia puede anunciar una ventana, sin fecha ni sede por centro.
            from bs4 import BeautifulSoup
            from student import plain
            if not re.search(r'\b(?:CTF|ciberliga|cyber league|captura la bandera)\b',title,re.I):continue
            body=plain(BeautifulSoup(node.findtext('{*}encoded') or node.findtext('description') or '','html.parser'))
            if not re.search(r'\b(?:dirigid[oa]|destinad[oa]|abiert[oa]) (?:al alumnado|a (?:los )?estudiantes)\b',body,re.I):continue
        elif not TOPIC.search(title) or re.search(r'máster en|últimas plazas|horario de',title,re.I):continue
        try:
            published=parsedate_to_datetime(node.findtext('pubDate') or '')
            if not published.tzinfo:continue
            age=descubrir.today()-published.date()
        except (ValueError,TypeError,OverflowError):continue
        if not timedelta()<=age<=timedelta(days=120):continue
        c.execute('INSERT OR REPLACE INTO press VALUES(?,?,?,?,?)',(link,title,src['publisher'],published.isoformat(),url))
        links.append((title,link))
    return links


def latest(c):
    return [dict(url=url,title=title,source=name,published=published,feed=feed,kind='Noticia')
            for url,title,name,published,feed in c.execute("""SELECT * FROM press
                WHERE date(published)>=date(?,'-120 days') ORDER BY datetime(published) DESC,url LIMIT 30""",
                (str(descubrir.today()),))]


def directory(c,src,doc):
    from student import plain,organization,supplement,town
    url,text,soup=doc
    count=0
    if src['adapter']=='formula':
        if 'equipos universitarios de Formula Student en España' not in text:raise ValueError('Sin ámbito español')
        for card in soup.select('a.team-card[href^="/equipo/"]'):
            if not card.select_one('.badge-active'):continue
            parts=[card.select_one(sel) for sel in ('.team-card-name','.team-card-uni','.team-card-meta span')]
            if not all(parts):continue
            name,uni,city=map(plain,parts)
            city=city.removeprefix('📍').strip()
            if not town(c,city):city=None
            if re.search(r' \((CV|EV|DV)\)$',name):continue
            team=organization(c,doc,name,'Formula Student',plain(card),uni,city)
            profile=urljoin(url,card['href'])
            if estilos.host(profile)==estilos.host(url):
                supplement(c,'organization',team,(url,str(card),'a.team-card[href]'),'profile',profile,str(card))
            supplement(c,'organization',team,doc,'university',uni,plain(card))
            if city:supplement(c,'organization',team,doc,'city',city,plain(card))
            count+=1
    else:
        if 'Asociaciones de estudiantes' not in text:raise ValueError('Directorio UC3M desconocido')
        for block in soup.select('div.row.texto'):
            if not block.h2:continue
            name=plain(block.h2)
            line=plain(block)
            match=TECH.search(line)
            if name.upper()=='MAD FORMULA TEAM':continue
            if not match and (not block.select_one('p,a[href]') or re.search(r'alumni|antiguos alumnos',name,re.I)):continue
            from campus_sources import websites
            links=list(websites(block.select('a[href]')))
            marker=block.find_previous('a',class_='noEnlace')
            city=plain(marker) if marker else None
            if city not in ('Leganés','Getafe','Colmenarejo'):city=None
            ident=organization(c,doc,name,'Asociación estudiantil',line[:match.end()] if match else name,'Universidad Carlos III de Madrid',city,links)
            import charlas
            charlas.links_in_card(c,ident,url,block.select('a[href]'),social_only=True)
            if city:supplement(c,'organization',ident,doc,'city',city,city)
            count+=1
    if not count:raise ValueError('Directorio sin resultados')


def community(c,src,doc):
    """Agenda asociada, separada de las fichas que acreditan un evento estudiantil."""
    from student import document,hold
    import json,panorama
    url,text,soup=doc
    if src['quote'] not in text:raise ValueError('Falta el vínculo estudiantil del canal')
    from student import destination
    import rastreo
    def luma(value):
        if not isinstance(value,str):return None
        try:
            host,path=destination(value)
            if host=='luma.com':return 'https://luma.com'+path
        except (ValueError,TypeError):return None
    if not luma(url) or luma(url)!=luma(src.get('url',url)):raise ValueError('Cambio de agenda')
    links={}
    for anchor in soup.select('a[href]'):
        target=luma(urljoin(url,anchor['href']))
        if target and re.fullmatch(r'https://luma\.com/[a-z0-9]{8}',target):
            links[target]=(0,dict(id=url,url=target))
    for link in rastreo.batch(c,{url:links},12):
        target=link['url']
        try:
            final,_,page=document(target)
            if luma(final)!=target:continue
            for node in page.select('script[type="application/ld+json"]'):
                try:items=list(descubrir.events(json.loads(node.string or '')))
                except (TypeError,ValueError):continue
                for item in items:
                    parties=item.get('organizer') or []
                    if isinstance(parties,dict):parties=[parties]
                    if not any(isinstance(p,dict) and luma(p.get('url'))==luma(url) and p.get('name')==src['publisher'] for p in parties):continue
                    if luma(item.get('url'))!=target:continue
                    record=panorama.session(item,target,dict(kind='luma',url=url))
                    if not record:
                        if str(item.get('eventStatus')).endswith(('EventCancelled','EventPostponed')):
                            c.execute('DELETE FROM community_links WHERE url=?',(target,))
                        continue
                    c.execute('INSERT OR REPLACE INTO community_links VALUES(?,?,?,?,?,?,?)',
                        (target,record['name'],src['publisher'],record['city'],record['start'],record['end'],url))
        except Exception as error:
            hold(c,'event',target,'channel_detail_error',dict(error=type(error).__name__))


def upcoming(c):
    import charlas
    return charlas.offers(c)+[dict(url=url,title=title,source=name,city=city,start=start,end=end,feed=feed,kind='Comunidad')
            for url,title,name,city,start,end,feed in c.execute("""SELECT * FROM community_links
              WHERE end>=? AND NOT EXISTS(SELECT 1 FROM events WHERE source_url=community_links.url AND status='active')
              ORDER BY start,url LIMIT 8""",(str(descubrir.today()),))]
