"""Agendas públicas de campus. Los índices devuelven exclusivamente URL de fichas."""
from dataclasses import dataclass, field
from datetime import timedelta
import json
import re
from urllib.parse import unquote, urlsplit

from bs4 import BeautifulSoup
from defusedxml import ElementTree
from icalendar import Calendar

import agregadores as agg
import canales
import conectores
import descubrir
import ediciones
import estilos
import geografia
import noticias
import panorama
import student

# Una página adicional en el recorrido normal. La recuperación comparte el límite.
MAX_READS = 4
AGENDA = re.compile(r'\b(?:agendas?|axenda|eventos?|events?|esdeveniments|activitats|actos|actividades|diary)\b',re.I)
NEXT = re.compile(r'\b(?:siguiente|seguinte|següent|pr[oó]xim[oa] (?:mes|página)|next(?: page| month)?|cargar más|més resultats)\b|^[›»→]$',re.I)
# Los días sin año sirven para encontrar tarjetas. Nunca se completan ni salen del índice.
MONTH = (r'(?:ene(?:ro)?|feb(?:rero|rer|reiro|ruary)?|mar(?:zo|ç|ch)?|abr(?:il)?|may[o]?|jun(?:io|y|e|o)?|'
         r'jul(?:io|iol|y|lo)?|ago(?:sto?)?|sep(?:tiembre|tember)?|oct(?:ubre|ober)?|nov(?:iembre|embre|ember)?|'
         r'dic(?:iembre)?|gen(?:er)?|mai[g]?|set(?:embre)?|des(?:embre)?|xan(?:eiro)?|dec(?:embro|ember)?|'
         r'jan(?:uary)?|apr(?:il)?|aug(?:ust)?)')
DAY = r'(?:0?[1-9]|[12]\d|3[01])'
DATE = re.compile(r'\b(?:20\d\d-\d\d-\d\d|'+DAY+r'[./-](?:0?[1-9]|1[012])[./-](?:20)?\d\d|'
                  +DAY+r' (?:de |d[’\'])?'+MONTH+'|'+MONTH+r' '+DAY+r')\b',re.I)
FEED = re.compile(r'\.ics\b|/ics/?$|[?&]ical=|/feed/?$|/rss/?$|\b(?:rss|atom)\+xml|text/calendar',re.I)
SKIP = re.compile(r'\b(?:comentarios|comments|académico|academic|2030|deportiva|transparencia)\b',re.I)
EVENT_MAP = re.compile(r'(?:event|actividad|agenda|axenda|actos)',re.I)


def local(base,href):
    if not isinstance(href,str):return
    try:
        url = descubrir.public_url(href,base)
        if (url and len(url)<=1024 and noticias.allowed(url) and noticias.domain(url)==noticias.domain(base)
                and canales.canonical(url)!=canales.canonical(base)):
            return url.split('#')[0]
    except ValueError:
        return


def topic(title):
    return (not agg.CAMPUS_EXCLUDE.search(title) and not agg.REPORT.search(title)
            and not noticias.NOISE.search(title) and not noticias.REPORT.search(title)
            and (agg.CAMPUS_TECH.search(title) or noticias.topic(title)
                 or re.search(r'\b(?:ideat[oó]n|hackat[oó]|emprenedori[aá]|emprenedor\w*)\b',title,re.I)))


@dataclass
class Index:
    links: dict = field(default_factory=dict)
    follow: list = field(default_factory=list)
    dated: int = 0
    sample: str = ''

    def add(self,base,href,title,dated):
        url = local(base,href)
        if not url or not title or noticias.SKIP.search(url):return
        if dated:self.dated += 1
        elif not self.sample:self.sample = url
        if topic(title):self.links.setdefault(url,None)


def cards(index,base,soup):
    """Drupal Views, Liferay y tarjetas sin clases estables. Acotar la fecha a una ficha."""
    for node in soup.select('nav,footer,aside,[role=navigation],.breadcrumb'):
        node.decompose()
    for a in soup.select('a[href]')[:900]:
        title = student.plain(a) or a.get('title','')
        if not title:
            card = a.find_parent(class_=re.compile(r'\bcard--event\b'))
            heading = card and card.find(['h2','h3','h4'])
            if heading:title = student.plain(heading)
        if not 5<=len(title)<=350 or not local(base,a['href']):continue
        if not urlsplit(base).path.strip('/') and not AGENDA.search(estilos.host(base)):
            if not AGENDA.search(a['href']):continue
        if '/categorias/' in a['href']:continue
        block = a
        for _ in range(11):
            if not block or block.name in ('body','main','html','ul'):break
            label = student.plain(block)
            if len(label)>1200:break
            stamp = block.find('time',datetime=True)
            if DATE.search(label) or (stamp and descubrir.iso_day(stamp['datetime'])):
                # No compartir fecha entre hermanos ni confundir una lista de noticias.
                if (len(block.select('article,.views-row,.asset-summary'))>1
                        or len({n['href'] for n in block.select('a[href]') if len(student.plain(n))>=10 and '/categorias/' not in n['href']})>3):break
                index.add(base,a['href'],title,True)
                break
            if block.name in ('article','li','tr') or 'views-row' in block.get('class',[]):break
            block = block.parent


def html(index,base,raw,home):
    soup = BeautifulSoup(raw,'html.parser')
    for row in panorama.structured(raw):
        if not descubrir.iso_day(row.get('startDate')):continue
        href = row.get('url') or row.get('@id')
        if not href:
            # Algunas agendas publican el enlace solo en la descripción.
            found = re.findall(r'https://[^\s<>"\']+',str(row.get('description','')))
            if len(found)==1:href = found[0]
        index.add(base,href,conectores.clean(row.get('name')),True)
    options = {}
    for a in soup.select('link[href],a[href]'):
        href = local(base,a['href'])
        if not href or SKIP.search(href):continue
        text = student.plain(a) or a.get('title','')
        rel = a.get('rel',[])
        if ('next' in rel or NEXT.fullmatch(text.strip(' ›»→')) or text in ('›','»','→')
                or re.fullmatch('Pàgina siguiente|Páxina Seguinte Seguinte',text,re.I)):
            if not re.search('prev|anterior|pasad|past',href,re.I):options.setdefault('next',href)
        elif FEED.search(href) or FEED.search(a.get('type','')):
            if (AGENDA.search(href) or 'calendar' in a.get('type','') or '.ics' in href
                    or AGENDA.search(text+' '+a.get('title',''))):
                options.setdefault('feed',href)
            elif not home and 'alternate' in rel and FEED.search(a.get('type','')):
                options.setdefault('alternate',href)
        elif home and len(text)<=48 and AGENDA.search(text) and not SKIP.search(text):
            if not re.search(r'20\d\d|\d{1,2}/\d{1,2}',text):options.setdefault('agenda',href)
        elif 'https://api.w.org/' in rel and href.endswith('/wp-json/'):
            options['types'] = href+'wp/v2/types'
    if not home or AGENDA.search(urlsplit(base).path):
        cards(index,base,soup)
    if not index.dated and 'alternate' in options:
        options.setdefault('feed',options['alternate'])
    index.follow.extend(options[k] for k in ('agenda','next','feed','types') if k in options)


def parse(base,raw,*,home=False):
    index = Index()
    body = raw.lstrip('\ufeff \t\r\n')
    if body.startswith('BEGIN:VCALENDAR'):
        for event in Calendar.from_ical(body).walk('VEVENT')[:500]:
            if str(event.get('STATUS','')).upper()=='CANCELLED':continue
            href = str(event.get('URL') or event.get('DESCRIPTION',''))
            if not re.fullmatch(r'https://\S+',href):continue
            index.add(base,href,str(event.get('SUMMARY','')),bool(event.get('DTSTART')))
    elif body.startswith(('[','{')):
        data = json.loads(body)
        if isinstance(data,dict) and 'events' not in data:
            # Descubrimiento del rest_base real, sin suponer /wp/v2/posts.
            for slug,row in data.items():
                if not isinstance(row,dict) or not re.fullmatch(r'(?:ajde_|mec-|tribe_)?(?:eventos?|events?|actos?|actividad)',slug):continue
                path = row.get('rest_base','')
                if re.fullmatch('[a-zA-Z0-9_-]+',path):
                    index.follow.append(base.rsplit('/',1)[0]+'/'+path+'?_fields=link,title,date&per_page=100')
            return index
        rows = data if isinstance(data,list) else data['events']
        for row in rows[:100]:
            if row.get('status','publish')!='publish' or row.get('hide_from_listings'):continue
            title = row.get('title','')
            if isinstance(title,dict):title = title.get('rendered','')
            index.add(base,row.get('link') or row.get('url'),conectores.clean(title),
                      descubrir.iso_day(row.get('start_date')))
        if isinstance(data,dict) and data.get('next_rest_url'):index.follow.append(data['next_rest_url'])
        if isinstance(data,list) and len(rows)==100 and 'per_page=100' in base and '&page=' not in base:
            index.follow.append(base+'&page=2')
    elif re.search(r'<(?:rss|feed|urlset|sitemapindex)\b',body[:800],re.I):
        tree = ElementTree.fromstring(body)
        # Symposium. Conservar su selección y su límite de 500 entradas.
        if tree.tag.endswith('urlset') and re.search(r'/\d+/detail/[^/]+\.html',body):
            index.links.update(dict.fromkeys(url for url,kind in agg.candidates(
                dict(adapter='sitemap',agenda=True),(base,raw,None))))
            for node in tree.findall('{*}url')[:500]:
                href = local(base,node.findtext('{*}loc'))
                if href and estilos.host(href)==estilos.host(base) and re.fullmatch(r'/\d+/detail/[^/]+\.html',urlsplit(href).path):
                    index.sample = href
                    break
            return index
        for node in tree.findall('{*}sitemap'):
            href = node.findtext('{*}loc') or ''
            if EVENT_MAP.search(urlsplit(href).path) and not re.search('taxonom|categor|tags|list',href):
                index.follow.insert(0,href)
        cutoff = str(descubrir.today()-timedelta(days=120))
        for node in tree.findall('{*}url'):
            href = node.findtext('{*}loc') or ''
            stamp = descubrir.iso_day(node.findtext('{*}lastmod'))
            if stamp and stamp<cutoff:continue
            path = urlsplit(href).path.rstrip('/')
            if AGENDA.fullmatch(path.split('/')[-1]):
                index.follow.append(href)
                continue
            if EVENT_MAP.search(urlsplit(base).path) or AGENDA.search(path):
                index.add(base,href,unquote(path.split('/')[-1]).replace('-',' '),False)
        for node in tree.findall('./{*}channel/{*}item')+tree.findall('{*}entry'):
            tag = node.find('{*}link')
            if tag is None:continue
            index.add(base,tag.get('href') or tag.text,conectores.clean(node.findtext('{*}title')),
                      descubrir.iso_day(node.findtext('{*}startDate')))
    else:html(index,base,body,home)
    return index


def has_date(raw):
    """Sondeo de salud para XML, RSS y WordPress que solo fechan la publicación."""
    if any(descubrir.iso_day(row.get('startDate')) for row in panorama.structured(raw)):return True
    soup = BeautifulSoup(raw,'html.parser')
    for node in soup.select('nav,footer,aside,.related,.sidebar,[itemprop=datePublished],time.published'):
        node.decompose()
    block = soup.select_one('.elementor-location-single') or noticias.content(soup,noticias.headline(soup))
    if not block:return False
    for node in block.select('article,.views-row'):node.decompose()
    return bool(block.select_one('[itemprop=startDate][datetime]') or DATE.search(student.plain(block)))


def read(src):
    """Un único presupuesto para el índice, la paginación y la recuperación."""
    base = src['url']
    home = src.get('home') or 'https://'+estilos.host(base)+'/'
    domain = noticias.domain(base)
    def allowed(url):
        return noticias.allowed(url) and noticias.domain(url)==domain

    todo = [base]
    visited = set()
    links = {}
    valid = None
    error = ''
    reads = 0
    while todo and reads<MAX_READS:
        url = todo.pop(0)
        if canales.canonical(url) in visited:continue
        visited.add(canales.canonical(url))
        reads += 1
        try:
            raw,final = estilos.fetch(url,allow=allowed)
            visited.add(canales.canonical(final))
            is_home = canales.canonical(final)==canales.canonical(home)
            page = parse(final,raw,home=is_home or url==home)
            if is_home and url==base==home:
                cards(page,final,BeautifulSoup(raw,'html.parser'))
            # La fecha editorial de un feed no basta para considerar viva la agenda.
            if page.sample and not page.dated and reads<MAX_READS:
                reads += 1
                probe,target = estilos.fetch(page.sample,allow=allowed)
                same = canales.canonical(target)==canales.canonical(page.sample)
                brief = re.match(r'/(\d+)/detail/',urlsplit(page.sample).path)
                if brief and estilos.host(target)==estilos.host(page.sample):
                    same |= urlsplit(target).path.startswith('/agenda/show_event/'+brief[1]+'/')
                if same and has_date(probe):
                    page.dated = 1
            if page.dated:
                links.update(page.links)
                if valid:break
                valid = final
                # Solo una página posterior o un calendario complementario.
                todo.clear()
            children = [v for x in page.follow if (v:=local(final,x))]
            if valid and not page.dated:break
            if valid:
                todo.extend([v for v in children if not v.endswith('/wp/v2/types')][:1])
            else:
                todo.extend(children[:2])
                if is_home or url==home:
                    rules = estilos.policy(estilos.host(final),allow=allowed)
                    maps = rules.site_maps() or ['/sitemap.xml']
                    todo.extend(v for x in maps[:2] if (v:=local(final,x)))
        except Exception as exc:
            if not error:error = str(exc)[:65] if isinstance(exc,ValueError) else type(exc).__name__
        if not valid and canales.canonical(home) not in visited and home not in todo:
            todo.append(home)
    if not valid:raise ValueError('Agenda sin fichas fechadas'+(' · '+error if error else ''))
    return valid,'',tuple(links)


PUBLIC = re.compile(
    r'\b(?:la (?:actividad|participación) está abierta a estudiantes|'
    r'espacio abierto(?: y \w+)? en el que (?:el )?estudiantado, (?:PDI|profesorado)|'
    r'Para quién Estudiantes de la Universidad)\b',re.I)


def pairs(body,labels):
    for node in body.select('li, tr, dt'):
        if node.name=='dt':
            key,value=node,node.find_next_sibling('dd')
        else:
            children = node.find_all(recursive=False)
            if len(children)!=2:continue
            key,value = children
        if value and re.fullmatch(r'\W*(?:'+labels+r')\s*:?\s*',student.plain(key),re.I):
            yield student.plain(value)


def labelled_dates(body,text,title,*,past=False):
    # Sin inferencias editoriales. La fecha rotulada y la de la prosa deben coincidir.
    dates = {}
    schedule,conflict = noticias.fechas.choose(text,None,None,past=past)
    if past and conflict:return
    if schedule:
        start,end,fields = schedule
        dates[start,end] = fields
    labels = list(pairs(body,'Fecha|Fecha del evento'))
    after_title = text.partition(title)[2].strip()
    if (body.select_one('h1') and re.match(r'^\d{1,2} [A-Za-z]{3} 20\d\d',after_title)
            and re.search(r'\bDe \d{1,2}[:.]\d{2} horas',after_title[:110])):
        labels.append(after_title.split(' De ',1)[0])
    for label in labels:
        intervals = list(ediciones.intervals(label))
        if not intervals:return
        for match,a,b in intervals:
            if (a<=descubrir.today() and not (past and b<descubrir.today())) or match[0] not in text:return
            key = str(a),str(b)
            dates[key] = dict(start=(key[0],match[0]),end=(key[1],match[0]))
    if len(dates)!=1:return
    (start,end),fields = dates.popitem()
    for attr,expected in (('startDate',start),('endDate',end)):
        for node in body.select(f'[itemprop="{attr}"]'):
            if descubrir.iso_day(node.get('datetime') or node.get('content'))!=expected:return
    return start,end,fields


def venue_label(url,soup):
    """EventON a veces deja location vacío y publica la sede junto a la ficha."""
    if not estilos.host(url).endswith('.es') or len(soup.select('h1'))!=1:return
    cells = [n for n in soup.select('.evcal_evdata_cell') if n.h3
             and student.plain(n.h3).startswith('Lugar de realización del evento')]
    if len(cells)!=1:return
    node = cells[0].select_one('.evo_data_val')
    value = student.plain(node) if node else ''
    m = re.fullmatch(r'(?:Auditorio|Aula|Salón de actos) de la Universidad de ([\w -]+)',value)
    if m and estilos.norm(m[1]) in geografia.CITY_KEYS:
        return None,dict(country=('ES',value),modality=('presencial',value))


def detail(doc,organizations,*,past=False):
    """Nunca completar una ficha con la tarjeta, la fecha editorial ni el pie de otra."""
    url,original,soup = doc
    if agg.structured(soup,url)[0]:
        return agg.extract(doc,campus=True,organizations=organizations,past=past)
    for node in soup.select('nav,aside,footer,.related,.sidebar,.breadcrumb,[role=navigation]'):
        node.decompose()
    if single:=soup.select_one('.elementor-location-single'):
        for node in single.select('article,.views-row'):node.decompose()
        # Elementos relacionados del pie pueden incluir otras convocatorias.
        marker = single.find(string=re.compile(r'^\s*(?:Noticias|Actividades) relacionadas\s*$',re.I))
        while marker and marker is not single:
            for sibling in marker.find_next_siblings():sibling.decompose()
            marker = marker.parent
        soup = single
    title = noticias.headline(soup)
    if (not title or len(title)>165 or not topic(title)
            or soup.select_one('article + article,.views-row + .views-row,.asset-summary + .asset-summary')
            or len(soup.select('h1'))!=1 or student.plain(soup.h1)!=title):return
    body = noticias.content(soup,title)
    if not body:return
    for node in body.select(noticias.PUBLISHED+',time:not([itemprop]),[itemprop=dateModified],.updated,form'):
        node.decompose()
    text = student.plain(body)
    if (agg.CANCELLED.search(original) or ediciones.withdrawn({},text) or noticias.REPORT.search(text[:210])
            or re.search(r'\b(?:multisede|multicampus|varias sedes|h[ií]brid[oa]|dos sesiones|curso de pago|'
                         r'(?:precio|coste|tarifa|matrícula|inscripción)\b[^.]{0,20}[1-9]\d*\s*(?:€|euros))',text,re.I)):return
    if re.search(r'\bcurso\b',title,re.I) and not re.search(r'gratuit[ao]|sin coste',text,re.I):return
    scope = agg.news_scope(body,text,organizations,title)
    if not scope:
        for sentence in re.split(r'(?<=[.!?;])\s+',text):
            if re.search(r'\b(?:no|anterior|pasad[ao]|beca|primaria|infantil|créditos?|tarifa|descuento)\b',sentence,re.I):continue
            if m:=PUBLIC.search(sentence):
                scope = dict(eligibility=('audience',m[0]))
                break
    if not scope and not agg.ONLINE.search(text):scope = agg.campus_open(url,title,text)
    if not scope or title not in original:return
    schedule = labelled_dates(body,text,title,past=past and "organizationId" in scope)
    if not schedule:return
    start,end,fields = schedule
    for m,a,b in ediciones.intervals(text):
        left,_ = ediciones.context(text,m)
        if noticias.CELEBRATES.search(left) and not ediciones.EXCLUDE.search(left):
            if (str(a),str(b))!=(start,end):return
    place = agg.news_place(url,title,text,body,[],scope)
    towns = {}
    for pair in pairs(body,'Ciudad|Municipio|Localidad'):
        if town:=geografia.CITY_KEYS.get(estilos.norm(pair)):towns[town]=pair
    if towns:
        town = ediciones.unique(towns,'ambiguous_location')
        if (place and place[0] and place[0]!=town) or re.search(r'\bonline|virtual|en línea',text,re.I):return
        place = town,dict(city=(town,towns[town]))
    if not place:
        # Un aula junto a una universidad y una comunidad españolas acredita el país, no la ciudad.
        venue = re.search(r'\bUniversidad de (?:'+'|'.join(map(re.escape,agg.REGIONES))+r') Aula \d+\b',text)
        if not venue or not estilos.host(url).endswith('.es') or re.search('online|virtual|en línea',text,re.I):return
        place = None,dict(country=('ES',venue[0]),modality=('presencial',venue[0]))
    city,location = place
    category = 'Competiciones' if re.search('ideat[oó]n',title,re.I) else panorama.category(title)
    item = dict(name=title,url=url,type=category,city=city,start=start,end=end)
    if 'modality' in location:item['modality']=location['modality'][0]
    fields.update(scope)
    fields.update(location)
    fields.update(name=(title,title),url=(url,ediciones.Markup(url,'URL final')),type=(category,title))
    return item,fields,[]
