"""IEEE vTools v8. Una página por turno, con la misma ventana hasta el final.

https://events.vtools.ieee.org/api/doc/events: «Supplying spoid without a named
feed also returns a 400 error». No se localizó un UID público de la Sección España.
robots.txt pide 60 s entre peticiones, también tras consultar el propio robots.
"""
from datetime import datetime, timedelta
from time import monotonic
from urllib.parse import parse_qs, urlsplit
import json
import re

from bs4 import BeautifulSoup

import agregadores
import canales
import descubrir
import ediciones
import estilos
import geografia
import panorama
import redes
import student
import convocatoria
import turnos

HOST = 'events.vtools.ieee.org'
SECTION = 'R80023'
ADMIN = re.compile(
    r'\b(?:excom|executive committee|treasur(?:y|er)|administrativ\w*|board|chapter chairs?|'
    r'private meeting|officer training|annual general meeting|student branches meeting|'
    r'junta directiva|comit[eé] ejecutivo|asamblea|elecciones|reuni[oó]n interna)\b', re.I)
FP = re.compile(r'\b(?:jornadas?|taller|encuentro|hackath[oó]n) (?:de )?(?:FP|formaci[oó]n profesional)\b', re.I)
PUBLIC = re.compile(
    r'\b(?:para (?:acercar|reunir) a (?:profesionales,? )?estudiantes|'
    r'(?:aims to equip|designed for|welcomes) (?:graduate |undergraduate |PhD )?students|'
    r'student workshop session)\b', re.I)
UNIVERSITY = re.compile(r'\b(?:universitari[oa]s?|(?:university|undergraduate|graduate|PhD) students|'
                        r'doctorand[oa]s?|(?:winter|summer) school)\b', re.I)


def prepare(c,config):
    """Adelantar robots solo si toca leer. Mientras tanto avanzan las otras colas."""
    for src in config.get('agregadores',[]):
        if src['adapter']!='vtools' or estilos.host(src['url'])!=HOST:continue
        if c.execute("SELECT 1 FROM sqlite_master WHERE name='aggregate_pages'").fetchone():
            if c.execute('SELECT 1 FROM aggregate_pages WHERE key=? AND next_read>?',
                         (canales.canonical(src['url']),student.now())).fetchone():continue
        try:estilos.policy(HOST,allow=lambda u:estilos.host(u)==HOST)
        except Exception:pass  # La política fallida queda en caché y se registra al leer.


def branch_key(name):
    # En la UPM hay dos ramas. No colapsar las sedes con institution().
    name = re.sub(r',\s*[A-Z]+\d+(?:/[A-Z]+\d+)*$','',name.removeprefix('IEEE · ')).strip()
    if name.startswith(redes.UPM+'. '):return estilos.norm(name)
    if estilos.norm(name)=='universidadnacionaldeeducacionadistancia':
        name = 'Universidad de Educación a Distancia'
    return estilos.norm(redes.institution(name))


def branch(c,a):
    hosts = [a['primary-host'],*(a.get('cohosts') or [])]
    names = [branch_key(h['name']) for h in hosts if h.get('section_spoids')==SECTION
             and h.get('type_code') in ('STBR','BRCH','STB','SB','SBC','SBA')
             and h.get('name')]
    if not names:return
    rows = c.execute("""SELECT id,name FROM organizations WHERE kind='IEEE Student Branch'
                        AND status='active' AND verified_at IS NOT NULL""").fetchall()
    for name in names:
        matches = [r for r in rows if branch_key(r['name'])==name]
        if len(matches)==1:return matches[0]


def place(a,country,org):
    mode = a.get('location-type')
    if country and (country.get('abbreviation')!='ES' or country.get('name')!='Spain'):return
    if mode=='virtual':
        # Las videoconferencias no tienen país en v8. Exigir rama española acreditada.
        if not org or any(a.get(k) for k in ('address1','address2','city','postal-code')):return
        return None,'online'
    if mode not in ('physical','hybrid') or not country:return
    city = geografia.CITY_KEYS.get(estilos.norm(a.get('city') or ''))
    if not city or not (a.get('address1') or a.get('building')):return
    postal = str(a.get('postal-code') or '').strip()
    if postal and city not in geografia._POSTAL.get(postal,()):return
    return city,'hybrid' if mode=='hybrid' else 'presencial'


def extract(c,a,text,country,category):
    name = a.get('title')
    if not name or a.get('publish') is not True or a.get('cancelled') is not False:return
    if category.get('name') not in ('Technical','Professional','Nontechnical','Humanitarian'):return
    if ADMIN.search(text) or agregadores.CANCELLED.search(text):return
    org = branch(c,a)
    location = place(a,country,org)
    if not location:return
    city,mode = location
    tz = (a.get('time-zone') or {}).get('name')
    if tz not in ('Europe/Madrid','Atlantic/Canary') or not a.get('end-time'):return
    days = descubrir.channel_dates(a.get('start-time'),a['end-time'],city,tz)
    if not days or days['end']<str(descubrir.today()):return
    item = dict(name=name,url=a['link'],type=panorama.category(name),city=city,modality=mode,
                start=days['start'],end=days['end'],timezone=days['timezone'])
    quote = None
    if org:
        item.update(organizer=org['name'],nivel='universitario')
    elif FP.search(name) and (proof:=re.search(r'proyectos de fin de ciclo|alumnado de FP|estudiantes de FP',text,re.I)):
        item['nivel']='fp'
        quote = proof[0]
    else:
        quote = ediciones.audience(text)
        if not quote and (proof:=PUBLIC.search(text)):
            if re.search(r'\b(?:not|no)\b',text[max(0,proof.start()-25):proof.start()],re.I):return
            quote = proof[0]
        if not quote:return
        if re.search(r'\b(?:estudiantes|alumnado|alumnos) de (?:FP|formaci[oó]n profesional)\b',text,re.I):
            item['nivel']='fp'
        elif UNIVERSITY.search(name+' '+quote):item['nivel']='universitario'
    if quote:
        start = text.index(quote)
        quote = text[max(0,start-48):start+len(quote)+64]
    return item,org,quote


def ingest(c,api,row,related,blocked):
    a = row['attributes']
    ident = row['id']
    url = a.get('link')
    if not re.fullmatch(r'\d+',ident) or url!=f'https://{HOST}/m/{ident}' or url in blocked:return
    if (a.get('primary-host') or {}).get('section_spoids')!=SECTION:return
    def resolve(field):
        ref = row['relationships'][field]['data']
        return related[ref['type'],ref['id']] if ref else {}
    country,category = resolve('country'),resolve('category')
    text = (a.get('title') or '')+' '+student.plain(BeautifulSoup(a.get('description') or '','html.parser'))
    result = extract(c,a,text,country,category)
    previous = c.execute("SELECT result FROM aggregate_pages WHERE key=? AND kind='vtools_event'",(url,)).fetchone()
    if result:
        item,org,quote = result
        # Conservar la proyección acreditativa, no el listado mundial ni sus contactos.
        data = {k:a.get(k) for k in ('title','link','start-time','end-time','time-zone','location-type',
                'city','address1','postal-code','building','primary-host','cohosts','publish','cancelled')}
        data.update(country=country.get('abbreviation'),category=category['name'])
        if quote:data['audienceExcerpt'] = quote
        data.update(convocatoria.excerpt(text))
        raw = json.dumps(data,ensure_ascii=False,sort_keys=True)
        doc = url,raw,f'{api} data[id={ident}].attributes (title, description) + relationships.country/category → included'
        fields = {k:(v,raw) for k,v in item.items() if v is not None}
        fields['eligibility'] = ('organizer' if org else 'audience'),raw
        if org:fields['organizationId'] = org['id'],raw
        status = agregadores.save(c,doc,(item,fields,[]),blocked,campus=True)
    else:status = 'discarded'
    if status=='discarded' and previous:
        src = dict(url=url,result=previous[0])
        doc = url,'cancelled' if a.get('cancelled') is True else text,''
        status = agregadores.doubt(c,src,doc,status)
    if status in ('verified','doubt','withdrawn'):
        c.execute("""INSERT INTO aggregate_pages(key,url,kind,seen,last_read,result)
                     VALUES(?,?,'vtools_event',?,?,?) ON CONFLICT(key) DO UPDATE SET
                     seen=excluded.seen,last_read=excluded.last_read,result=excluded.result""",
                  (url,url,student.now(),student.now(),status))
    return status


def read(src):
    # El límite local también evita esperar otros 60 s ante un reintento HTTP.
    try:
        with turnos.until(monotonic()+72):
            raw,final = estilos.fetch(src['url'],max_pause=60,allow=lambda u:estilos.host(u)==HOST)
    except turnos.Deferred:
        turnos.check()  # Respetar el plazo global aunque se agote primero el local.
        raise TimeoutError('vTools')
    if final!=src['url']:raise ValueError('Redirección vTools')
    page = json.loads(raw)
    paging = page['meta']['paging']
    if (page['meta']['version']!='vTools Api::V8' or int(paging['page'])!=src['page']
            or paging['limit']!=150 or not isinstance(page['data'],list)):
        raise ValueError('Paginación vTools desconocida')
    return page


def run(c,src,blocked,stats):
    """La URL de la fila raíz conserva el cursor. Una ausencia nunca retira fichas."""
    key = canales.canonical(src['url'])
    cursor = c.execute('SELECT url FROM aggregate_pages WHERE key=?',(key,)).fetchone()[0]
    day = descubrir.today()
    params = parse_qs(urlsplit(cursor).query)
    span = params.get('span',[f'{day}~{day+timedelta(days=182)}'])[0]
    number = int(params.get('page',[1])[0])
    def target(n):return f'{key}?span={span}&limit=150&page={n}'
    task = dict(url=target(number),page=number)
    for _,page in turnos.read([task],read):
        c.execute('SAVEPOINT vtools')
        try:
            if isinstance(page,Exception):raise page
            related = {(i['type'],i['id']):i['attributes'] for i in page['included']}
            results = [ingest(c,key,r,related,blocked) for r in page['data'] if r['type']=='events']
            more = number<int(page['meta']['paging']['total_pages'])
            cursor = target(number+1) if more else key
            hours = turnos.HOURS if more else turnos.window('agenda')
            failures,status = 0,'index'
            stats.update(r for r in results if r)
            turnos.observe(c,'agenda',key,student.now(),any(results))
        except Exception as exc:
            c.execute('ROLLBACK TO vtools')
            page = exc
            failures,status = src['failures']+1,'failed'
            hours = min(168,turnos.HOURS*2**min(failures-1,6))
            if failures>=3:cursor = key
        finally:c.execute('RELEASE vtools')
        stats[status]+=1
        student.monitored(c,dict(url=key,adapter='aggregate_vtools'),page)
        now = datetime.fromisoformat(student.now())
        c.execute("""UPDATE aggregate_pages SET url=?,last_read=?,next_read=?,failures=?,result=?
                     WHERE key=?""",(cursor,now.isoformat(),(now+timedelta(hours=hours)).isoformat(),
                                     failures,status,key))
        c.commit()
