"""Sarao aporta enlaces. Solo el documento del organizador llega al escritor.

https://saraoia.com/mcp («Datos abiertos con licencia CC BY 4.0»).
Comprobaciones y descartes en DESCUBRIDORES.md.
"""
from collections import Counter
from datetime import datetime, timedelta
import json
import re
from time import monotonic
from urllib.parse import urlsplit

from bs4 import BeautifulSoup
from defusedxml import ElementTree

import agregadores as agg
import canales
import descubrir
import ediciones
import estilos
import geografia
import panorama
import plataformas
import student
import turnos

SITE = 'https://saraoia.com'
DETAIL = re.compile(re.escape(SITE) + r'/evento/(20\d\d-\d\d-\d\d)-([a-z0-9-]+)')
SIGNAL = re.compile(r'hack|ctf\b|datath[oó]n|game[ -]?jam|\bggj?\d\d\b|universi|campus|'
                    r'estudiant|alumn|student|\b42\b|\betsii|\bchallenge\b', re.I)
# Aplicar también en todos los saltos (incluidos los de robots). No abrir formularios,
# acortadores, intermediarios no comprobados ni otras versiones del dominio bloqueado.
SKIP = re.compile(r'(?:^|\.)(?:forms\.(?:office\.com|cloud\.microsoft)|airtable\.com|typeform\.com|tally\.so|'
                  r'telegram\.org|t\.me|t\.co|bit\.ly|youtube\.com|wa\.me|onklub\.com|'
                  r'mlh\.com|hackathonspain\.com|saraoia\.com)$')
LIMIT = 5


def allowed(url):
    host = estilos.host(url).rstrip('.')
    if canales.RESTRICTED.search(host) or SKIP.search(host):return False
    if re.search(r'/(?:forms?|login|signin|api|admin)(?:/|$)',urlsplit(url).path,re.I):return False
    if host in ('luma.com','lu.ma'):
        return urlsplit(url).path=='/robots.txt' or bool(plataformas.LUMA_EVENT.fullmatch(url.replace('://lu.ma/', '://luma.com/')))
    return not ediciones.PLATFORM.search(host)


def sitemap(raw):
    root = ElementTree.fromstring(raw)
    if not root.tag.endswith('urlset'):raise ValueError('Sitemap de Sarao no reconocido')
    today = str(descubrir.today())
    for row in root.findall('{*}url'):
        url = row.findtext('{*}loc') or ''
        match = DETAIL.fullmatch(url)
        if match and len(url)<400 and (descubrir.iso_day(match[1]) or '')>=today and SIGNAL.search(match[2]):
            yield url,row.findtext('{*}lastmod') or ''


def outgoing(row):
    # Una web propia explícita tiene prioridad incluso si la inscripción está bloqueada.
    for field in ('organizer','offers'):
        links = row.get(field)
        for obj in links if isinstance(links,list) else [links]:
            if not isinstance(obj,dict):continue
            if field=='organizer' and obj.get('@type')!='Organization':continue
            try:url = descubrir.public_url(obj.get('url'),SITE)
            except ValueError:continue
            if not url or len(url)>800:continue
            url = url.split('#')[0]
            if 'utm_' in url:url = canales.canonical(url)
            if allowed(url):yield url


def known(c,row,city):
    keys = {canales.canonical(url) for url in outgoing(row)}
    for name,url,town in c.execute("""SELECT name,source_url,json_extract(payload,'$.city')
            FROM events WHERE status='active' AND start=?""",(descubrir.iso_day(row.get('startDate')),)):
        if canales.canonical(url) in keys:return True
        if town==city and canales.title_key(name)==canales.title_key(row['name']):return True
        # Los titulares de prensa pueden ser distintos. Solo omitir el salto si el
        # documento ya acreditado nombra el hackathon en esa ciudad y fecha.
        title = re.split(r'\b20\d\d\b',row['name'])[0].strip()
        if town==city and re.fullmatch(r'Hackath?[oó]n(?: [\w-]+){2,6}',title,re.I):
            if c.execute("""SELECT 1 FROM evidence e JOIN documents d ON e.document_sha256=d.digest
                    WHERE e.source_url=? AND e.field_path='start' AND e.value_json=? AND instr(d.body,?)>0""",
                    (url,json.dumps(row['startDate'][:10]),title+' '+city+' '+row['startDate'][:4])).fetchone():return True
    return False


def enqueue(c,url,kind,now,priority=1):
    # No reiniciar el plazo cada vez que la portada repite el enlace.
    c.execute("""INSERT INTO aggregate_pages(key,url,kind,seen,priority) VALUES(?,?,?,?,?)
        ON CONFLICT(key) DO UPDATE SET seen=excluded.seen,kind=excluded.kind,url=excluded.url,
        priority=excluded.priority,next_read=NULL,failures=0,result=NULL
        WHERE (kind=excluded.kind AND result NOT IN ('verified','doubt'))
           OR (kind='official' AND result='discarded')""",(canales.canonical(url),url,kind,now,priority))


def route(c,row,now,blocked):
    import comunidades_locales
    comunidades_locales.organizers(c,row,row.get('url') or SITE)
    city = geografia.event_place(row)[0]
    day = descubrir.iso_day(row.get('startDate'))
    if (not city or not day or day<str(descubrir.today()) or not isinstance(row.get('name'),str)
            or not SIGNAL.search(row['name']) or agg.REPORT.search(row['name'])):return 'filtered'
    if known(c,row,city):return 'duplicate'
    target = next(outgoing(row),None)
    if not target:return 'restricted'
    if canales.canonical(target) in blocked:return 'duplicate'
    enqueue(c,target,'sarao_official',now,int(not plataformas.CAMPUS.search(str(row.get('organizer')))))
    return 'linked'


def read(src):
    url = src['url']
    if src['kind']=='sarao_index':
        raw,_ = estilos.fetch(url,allow=lambda u:u in (url,SITE+'/robots.txt'))
        rows = dict(sitemap(raw))
        # La lista JSON-LD evita una descarga por hackathon, incluso para inscripciones cerradas.
        batch = {}
        if rows:
            html,_ = estilos.fetch(SITE+'/hackathons',allow=lambda u:u in (SITE+'/hackathons',SITE+'/robots.txt'))
            batch = {r['url']:r for r in panorama.structured(html) if r.get('url') in rows}
        return rows,batch
    if src['kind']=='sarao_detail':
        if not DETAIL.fullmatch(url):raise ValueError('URL de Sarao no válida')
        html,_ = estilos.fetch(url,allow=lambda u:u in (url,SITE+'/robots.txt'))
        rows = [r for r in panorama.structured(html) if r.get('url')==url]
        if len(rows)!=1:raise ValueError('Ficha de Sarao ambigua')
        return rows[0]
    html,final = estilos.fetch(url,allow=allowed)
    if not allowed(final):raise ValueError('Destino restringido')
    soup = BeautifulSoup(html,'html.parser')
    return final,student.plain(soup),soup


def index(c,page,now,blocked,stats):
    rows,batch = page
    for url,stamp in rows.items():
        row = batch.get(url)
        # En Sarao las fechas futuras suelen carecer de lastmod. Si cambia el
        # enlace de inscripción en la lista, reabrir solo esa pista.
        version = student.key(stamp) if stamp else student.key(
            {k:row.get(k) for k in ('name','startDate','location','offers','organizer')} if row else None)
        if turnos.discarded(c,'sarao',url,version):continue
        stats['sarao_hints'] += 1
        if row:
            result = route(c,row,now,blocked)
            stats['sarao_'+result] += 1
        else:enqueue(c,url,'sarao_detail',now)
        turnos.observe(c,'sarao',url,now,False,version)
    c.execute("DELETE FROM source_state WHERE via='sarao' AND substr(url,?,10)<?",
              (len(SITE+'/evento/')+1,str(descubrir.today())))
    return 'index'


def association(c,doc):
    """Página de una asociación verificada, con Event que apunta al programa en el mismo sitio."""
    url,text,soup = doc
    if not (role:=re.search(r'organizado por la asociación estudiantil ([A-Z]{3,15})\b',text)):return
    if re.search(r'\b(?:no|anterior|pasado)\b[^.?!]{0,80}$',text[:role.start()],re.I):return
    for node in soup.select('script[type="application/ld+json"]'):
        try:data = json.loads(node.string or '')
        except ValueError:continue
        if not isinstance(data,dict):continue
        graph = data.get('@graph',[])
        for org in graph:
            if not isinstance(org,dict) or org.get('@type')!='Organization' or org.get('name')!=role[1]:continue
            site = descubrir.public_url(org.get('url'),url)
            if not site or not org.get('@id') or not estilos.host(url).endswith('.'+estilos.host(site)):continue
            owners = [(i,n) for i,n,u in c.execute("""SELECT id,name,website FROM organizations
                      WHERE status='active' AND verified_at IS NOT NULL AND website IS NOT NULL""")
                      if canales.canonical(u)==canales.canonical(site)]
            if len(owners)!=1:continue
            events = list(descubrir.events(data))
            if len(events)!=1 or events[0].get('organizer')!={'@id':org['@id']}:continue
            event = events[0]
            if event.get('url')!=url.rstrip('/')+'/programa/':continue
            ident,name = owners[0]
            return event,ediciones.Markup(str(node.string),'@graph.Event'),dict(
                eligibility=('organizer',role[0]),organizationId=(ident,role[0]),organizer=(name,role[0]))


def landing(c,doc):
    """Casos de portada con un único acto, que no tienen la plantilla de una agenda."""
    url,text,soup = doc
    if len(soup.select('h1'))!=1 or agg.CANCELLED.search(text) or soup.select_one('s,del'):return
    heading = student.plain(soup.h1)
    if not heading or len(heading)>170 or ediciones.withdrawn({'name':heading},text):return
    scope = {}
    if info:=association(c,doc):
        row,mark,scope = info
        if not (str(row.get('name')).startswith(heading.split()[0]+' ') and panorama.TECH.search(heading)
                and len(list(panorama.structured(str(soup))))==1):return
    else:
        if soup.select_one('article + article'):return
        row,mark = agg.structured(soup,url)
        if row and estilos.norm(row.get('name',''))!=estilos.norm(heading):return
    name = row['name'] if row else heading
    if agg.REPORT.search(name):return
    if row:
        if row.get('eventStatus','EventScheduled').split('/')[-1]!='EventScheduled':return
        if not scope:
            if not re.search(r'hackath[oó]n|\b(?:ai|ia|tech)\b',name,re.I):return
            if quote:=ediciones.eligibility({},'',(row,mark),name):
                scope['eligibility'] = quote
            elif plataformas.LUMA_EVENT.fullmatch(url) and list(plataformas.calendars(row)):
                # Solo la invitación del evento alojado por la organización. Ni la sede
                # ni el nombre o la descripción genérica de su calendario acreditan público.
                description = str(row.get('description') or '')
                if re.search(r'\band students are (?:all )?welcome\b|\bels mateixos estudiants plantegen reptes\b',
                             description,re.I) and not re.search(r'\b(?:not|no|last year)\b.{0,50}students',description,re.I):
                    scope['eligibility'] = 'audience',ediciones.Markup(mark.raw,mark.selector+'.description')
        if not scope or not geografia.event_place(row)[0]:return
        start = descubrir.iso_day(row.get('startDate'))
        end = descubrir.iso_day(row.get('endDate',row.get('startDate')))
        if not start or not end or start>end or end<str(descubrir.today()):return
        dates = ediciones.schedule({},text,soup,(row,mark,start,end))
        place = agg.place(text,soup,(row,mark))
    else:
        # Una FAQ acredita fecha y sede. El contador de la cabecera por sí solo no basta.
        if not agg.HACK.search(name):return
        invitation = re.search(r'\bEstudiantes que pasan [^.;]{1,36} en el campus de [^.,;]{1,42}',text)
        if not invitation or not re.search(r'¿Cuándo y dónde es\? El \d',text):return
        if re.search(r'\b(?:no|pasad[ao]|anterior)\b[^.?!]{0,80}$',text[:invitation.start()],re.I):return
        scope['eligibility'] = 'audience',invitation[0]
        dates = ediciones.schedule({},text,soup,None)
        if not dates or not dates[0].start:return
        if not any(d.start==dates[0].start and d.end==dates[0].end and
                   '¿Cuándo y dónde es? El '+d.citation in text for d in ediciones.prose(text)):return
        place = agg.news_place(url,name,text,soup,[],scope)
    if not place or not place[0] or len(dates)!=1 or not dates[0].end or dates[0].end<str(descubrir.today()):return
    d = dates[0]
    kind = 'Hackathons' if re.search('hack',name,re.I) else panorama.category(name)
    if re.search(r'\bchallenge\b',name,re.I):kind = 'Competiciones'
    item = dict(name=name,url=url,start=d.start,end=d.end,city=place[0],type=kind)
    fields = dict(name=(name,mark or name),url=(url,ediciones.Markup(url,'URL final')),type=(kind,mark or name),
                  start=(d.start,d.citation),end=(d.end,d.citation),**scope,**place[1])
    return item,fields,[]


def verify(c,doc,blocked):
    import comunidades_locales
    comunidades_locales.observe(c,doc)
    url,text,soup = doc
    if canales.canonical(url) in blocked:return 'duplicate'
    hosted = plataformas.LUMA_EVENT.fullmatch(url)
    if hosted:
        row,_ = agg.structured(soup,url)
        if not row or row.get('url')!=url or not list(plataformas.calendars(row)):return 'discarded'
    if canales.normalized_host(url)=='entradium.com':return 'discarded'
    try:
        # extract limpia el árbol. Guardar el original para los conflictos y retiradas.
        result = agg.extract((url,text,BeautifulSoup(str(soup),'html.parser')))
        if result and hosted and not ediciones.audience(str(row.get('description') or '')):
            result = None
    except ediciones.Conflict as exc:
        if str(exc)!='listing':raise
        result = None
    if not result or result[2]:
        result = landing(c,doc) or result
    if not result:return 'discarded'
    item,fields,_ = result
    for level,pattern in (('escolar',r'\b(?:alumnado|alumnos|estudiantes|centros) de (?:primaria|secundaria|ESO|bachillerato)\b'),
                          ('fp',r'\b(?:alumnado|alumnos|estudiantes|centros) de (?:FP|formación profesional|ciclos formativos)\b'),
                          ('universitario',r'\b(?:talento universitario|estudiantes universitarios|estudiants de la Facultat|'
                                           r'Universidad de [\w ]{1,35} organizado por la asociación|'
                                           r'hosted by [\w ]{1,35} University|asociación estudiantil [\w ]{1,80} Universidad|'
                                           r'estudiantes de (?:la )?universidad)\b')):
        if m:=re.search(pattern,text,re.I):
            item['nivel'] = level
            fields['nivel'] = level,m[0]
            break
    return agg.save(c,doc,result,blocked,campus=True)


def process(c,src,page,now,blocked,stats):
    if src['kind']=='sarao_index':return index(c,page,now,blocked,stats)
    if src['kind']=='sarao_detail':return route(c,page,now,blocked)
    try:result = verify(c,page,blocked)
    except ediciones.Conflict:result = 'discarded'
    if result in ('discarded','review'):
        result = agg.doubt(c,src,page,result)
        if result=='discarded' and canales.normalized_host(page[0]) in ('luma.com','entradium.com'):
            for node in page[2].select('a[aria-label^="Website:"][href],a[rel~=author][href]'):
                url = descubrir.public_url(node['href'],page[0])
                if (url and len(url)<800 and allowed(url) and canales.canonical(url) not in blocked
                        and canales.normalized_host(url) not in ('luma.com','entradium.com')):
                    enqueue(c,canales.canonical(url),'sarao_official',now)
                    return 'linked'
    return result


def run(c,rows,now,blocked,stats):
    for src,page in turnos.read(rows,read):
        stats['sarao_reads'] += 1
        if src['kind']=='sarao_index' and not isinstance(page,Exception) and page[0]:
            stats['sarao_reads'] += 1
        c.execute('SAVEPOINT sarao')
        try:
            if isinstance(page,Exception):raise page
            result = process(c,src,page,now,blocked,stats)
        except Exception as exc:
            c.execute('ROLLBACK TO sarao')
            denied = isinstance(exc,ValueError) and str(exc) in ('HTTP 401','HTTP 403','robots','Destino restringido')
            result,page = ('restricted' if denied else 'failed'),exc
        finally:c.execute('RELEASE sarao')
        student.monitored(c,dict(url=src['url'],adapter=src['kind']),page)
        stats['sarao_'+result] += 1
        attempts = 0
        if result in ('verified','doubt','withdrawn'):hours = turnos.window('convocatorias')
        elif result=='index':hours = 24
        elif result in ('discarded','review','failed'):
            attempts = src['failures']+1
            hours = min(168,12*2**min(attempts-1,4))
        else:hours = 24*31  # Ya está en otra cola o solo se reabre con otra versión.
        later = datetime.fromisoformat(now)+timedelta(hours=hours)
        c.execute("""UPDATE aggregate_pages SET last_read=?,next_read=?,failures=?,result=?
                     WHERE key=?""",(now,later.isoformat(),attempts,result,src['key']))
        c.commit()


def refresh(c,sources,blocked):
    stats = Counter()
    now = student.now()
    for src in sources:
        if src['adapter']=='sarao' and src['url']==SITE+'/sitemap.xml':
            c.execute("""INSERT INTO aggregate_pages(key,url,kind,seen) VALUES(?,?,'sarao_index',?)
                         ON CONFLICT(key) DO UPDATE SET seen=excluded.seen""",(src['url'],src['url'],now))
    # Una pista sin acreditar expira a los 30 días. No retirar una ficha por
    # desaparición del índice ni interrumpir su verificación independiente.
    c.execute("""DELETE FROM aggregate_pages WHERE kind IN ('sarao_detail','sarao_official')
        AND julianday(?)-julianday(seen)>=30 AND NOT EXISTS
        (SELECT 1 FROM events WHERE status='active' AND source_url=aggregate_pages.url)""",(now,))
    c.commit()
    remaining = LIMIT
    with turnos.until(monotonic()+12):
        for kind in ('sarao_index','sarao_detail','sarao_official'):
            due = c.execute("""SELECT * FROM aggregate_pages WHERE kind=? AND (next_read IS NULL OR next_read<=?)
                ORDER BY coalesce(result IN ('verified','doubt'),0) DESC,last_read,priority,key""",(kind,now))
            rows = [dict(r) for r in due if r['key'] not in blocked]
            selected = list(turnos.alternate(rows,turnos.campus))[:remaining if kind=='sarao_official' else 1]
            try:run(c,selected,now,blocked,stats)
            except turnos.Deferred:
                # El límite local no debe marcar el resto de agregadores como incompleto.
                stats['sarao_deferred'] += 1
                break
            if kind=='sarao_detail':remaining -= len(selected)
    turnos.check()
    return stats
