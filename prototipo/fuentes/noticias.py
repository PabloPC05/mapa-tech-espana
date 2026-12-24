"""Prensa universitaria. Un índice solo propone URL, nunca datos de una ficha."""
from collections import Counter
import turnos
from datetime import date, datetime, timedelta
from email.utils import parsedate_to_datetime
from html import unescape
from time import monotonic
import json
import re
from urllib.parse import unquote, urlsplit
from zoneinfo import ZoneInfo

from bs4 import BeautifulSoup
from defusedxml import ElementTree

import agregadores as agg
import canales
import descubrir
import ediciones
import estilos
import evidencia
import operacion
import panorama
import student

# Mínimos para absorber ráfagas pequeñas. El censo fija el cupo en régimen.
QUOTAS = {'home': 8, 'index': 24, 'article': 32, 'series': 8}
PER_DOMAIN = 3
INDEX = re.compile(r'\b(?:not[ií]ci[ae]s|actuali[dt]a[dt]e?|novas|news|agenda|eventos|'
                   r'sala de pre[nm]sa|rss|novedades|novetats)\b',re.I)
CENTRE = re.compile(r'^(?:facultades? y escuelas|centros|escolas e facultades|'
                    r'(?:escuela|escola|facultad|facultat) .*?(?:inform|telecom|industri|polit.cn|engin|ingenier)|'
                    r'c[áà]tedras?(?: de (?:ciber|inform|tecnol|inteligencia))?|'
                    r'(?:web del )?par(?:que|c) cient.fic|centros? de investigaci.n|centro .*\bTIC\b)',re.I)
BRAND = re.compile(r'\b(?:\w*hack\w*|(?:data|idea|innova|code|game)th[oó]n|ctfs?|capture the flag|game ?jam|datat[oó]n)\b',re.I)
TECH = re.compile(r'\b(?:ia|ai|ciberseguridad|ciberseguretat|inform[áàa]tica|programaci[oó]n|'
                  r'rob[oó]tica|videojuegos|telecomunicaciones|inteligencia artificial)\b',re.I)
SKIP = re.compile(r'\.(?:pdf|zip|ics|docx?|pptx?|jpe?g|png|mp4|svg|gz)(?:$|\?)|'
                  r'/(?:login|wp-admin|form|forms|tag|author|inscripcion|registro)/',re.I)


def allowed(url):
    host = estilos.host(url).rstrip('.')
    return not (canales.RESTRICTED.search(host) or ediciones.PLATFORM.search(host)
                or re.search(r'(?:^|\.)(?:youtube\.com|youtu\.be|t\.me|t\.co|bit\.ly|wa\.me|forms\.office\.com)$',host))


def link(base,href):
    try:
        # Los directorios también contienen enlaces antiguos en HTTP. Solo probar HTTPS.
        url = descubrir.public_url(re.sub('^http:', 'https:', href.strip(), flags=re.I),base)
        if url and len(url)<600 and allowed(url) and not SKIP.search(url):
            url = url.split('#')[0]
            if canales.canonical(url)!=canales.canonical(base):
                return canales.canonical(url) if 'utm_' in url else url
    except (ValueError,AttributeError):
        return None


def domain(url):
    return '.'.join(estilos.host(url).split('.')[-2:])


PRIORITY = re.compile(r'\b(?:olimp[ií]ad\w*|competici[oó]\w*|concurso|tallers?|workshop|encuentro|'
                      r'trobada|robotics challenge|reto[s]? pr[áa]cticos|jornadas de formaci[oó]n)\b',re.I)
NOISE = re.compile(r'\b(?:premi[oa]s?|premiad\w*|guanyador\w*|galardon\w*|clasificad\w*|'
                   r'investigaci[oó]n|investigadores|investigadors|tesis|patrocina|convenio|'
                   r'partner|se incorpora|alianza|nombramiento|oferta de empleo|pr[aá]cticas externas|'
                   r'v[ií]deo resumen|[ée]xito de|ha participado|se llev[oó]|suspensi[oó]n)\b',re.I)


def topic(label):
    if NOISE.search(label) or REPORT.search(label) or agg.REPORT.search(label):return False
    return (BRAND.search(label) or agg.relevant(label) or
            re.search(r'\b(?:jornadas de formaci[oó]n|robotics challenge|[a-z]+jam|(?:agent|software) engineering)\b',label,re.I)
            or (TECH.search(label) or agg.CAMPUS_TECH.search(label) or descubrir.COMPUTING_TITLE.search(label))
            and (PRIORITY.search(label) or agg.MEETING.search(label)))


def channels(base,soup,maps=()):
    """Portada → canales anunciados. Una sola página de cada formato por centro."""
    options = {}
    for node in soup.select('link[href]'):
        rel = node.get('rel',[])
        url = link(base,node['href'])
        if not url or domain(url)!=domain(base):continue
        if 'alternate' in rel and re.search(r'(rss|atom)\+xml',node.get('type','')):
            if not re.search('comment|comentari',url,re.I):options.setdefault('rss',url)
        if 'https://api.w.org/' in rel and url.endswith('/wp-json/'):
            options['wp'] = url+'wp/v2/posts?_fields=link,date,title&per_page=100'
            options['map'] = url[:-len('wp-json/')]+'wp-sitemap.xml'
    for href in sorted(maps or (), key=lambda x:not INDEX.search(x)):
        if (url:=link(base,href)) and domain(url)==domain(base):
            options['map'] = url
            break
    for node in soup.select('a[href]'):
        label = student.plain(node) or node.get('title','') or node['href'].strip('/').split('/')[-1].replace('-',' ')
        if len(label)>46 or not INDEX.search(label):continue
        url = link(base,node['href'])
        if not url or domain(url)!=domain(base) or re.search(r'\d{4}/|\b20\d\d\b',label):continue
        if re.search(r'/tags?/|/noticia/[^/]+|protocolo-|[?&]date=',url):continue
        if re.search(r'\.xml$|/feed/$',url):options.setdefault('rss',url)
        else:options.setdefault('agenda' if re.search('agenda|eventos',label,re.I) else 'html',url)
    return options


def centres(base,soup):
    for node in soup.select('a[href]'):
        label = student.plain(node)
        if len(label)>110 or not CENTRE.search(label):continue
        url = link(base,node['href'])
        if url and domain(url)==domain(base):yield url


def entries(kind,base,raw):
    """Devuelve pistas (tipo, URL, título, fecha de publicación si la hay)."""
    if kind=='wp':
        posts = json.loads(raw)
        if not isinstance(posts,list):raise ValueError('WP')
        for p in posts:
            yield 'article',p['link'],unescape(p['title']['rendered']),p['date'][:10]
        if '&search=' not in base and len(posts)==100:
            for word in ('ctf','hackathon'):
                yield 'wp',base+'&search='+word,'',None
        return
    if kind in ('rss','map'):
        root = ElementTree.fromstring(raw)
        tag = root.tag.split('}')[-1]
        if tag=='sitemapindex':
            urls = [n.text for n in root.findall('./{*}sitemap/{*}loc') if n.text]
            news = [x for x in urls if re.search(r'notici|news|post-|event|sitemap-post',x,re.I)
                    and not re.search(r'/(?:va|en)/',x)]
            for u in (news or urls)[-4:]:yield 'map',u,'',None
        elif tag=='urlset':
            for n in root.findall('./{*}url'):
                url = n.findtext('{*}loc')
                if not url:continue
                # Slug solo para elegir qué abrir. lastmod no es fecha de publicación.
                slug = unquote(urlsplit(url).path.rstrip('/').split('/')[-1]).replace('-',' ')
                yield 'article',url,n.findtext('.//{*}title') or slug,n.findtext('.//{*}publication_date')
        elif tag in ('rss','feed','RDF'):
            for n in root.findall('.//{*}item')+root.findall('.//{*}entry'):
                a = n.find('{*}link')
                if a is None:continue
                day = n.findtext('{*}published')
                if not day and (stamp:=n.findtext('{*}pubDate')):
                    try:day = str(parsedate_to_datetime(stamp).date())
                    except (ValueError,TypeError,OverflowError):pass
                yield 'article',a.get('href') or a.text,n.findtext('{*}title') or '',day
        else:raise ValueError('Formato XML')
        return
    soup = raw
    for node in soup.select('a[href]'):
        label = student.plain(node) or node.get('title','')
        if not label:continue
        href = node['href']
        if kind=='html' and (m:=re.search(r'([?&]inici=)\d{4}-\d\d-\d\d&final=\d{4}-\d\d-\d\d$',href)):
            # El archivo ofrece un filtro GET de fechas. Recuperar dos meses ya cerrados.
            end = descubrir.today().replace(day=1)
            # Si el archivo visible corresponde a otro mes, pedir también el tramo
            # transcurrido del mes consultado. El filtro editorial sigue siendo obligatorio.
            if m[0][-10:] > str(descubrir.today()):
                yield 'archive',href[:m.start()]+m[1]+str(end)+'&final='+str(descubrir.today()),'',None
            for _ in range(2):
                last = end-timedelta(days=1)
                end = last.replace(day=1)
                yield 'archive',href[:m.start()]+m[1]+str(end)+'&final='+str(last),'',None
        if kind=='html' and ('next' in node.get('rel',[]) or re.match(r'^(siguiente|següent|seguinte)\b',label,re.I)):
            yield 'archive',href,'',None
        if not node.find_parent(['nav','footer']):yield 'article',href,label,None


PUBLISHED = ('[property="article:published_time"],[itemprop=datePublished],time.published,'
             'abbr.published:not(.dtstart),[title="Fecha de publicación"],.field--name-node-post-date,'
             '.field--name-created,.data_article,.data:has(.dia):has(.any)')
REPORT = re.compile(r'\b(?:premio (?:a|para)|premio recibido|guanyador\w*|guanya|gana|ganó|ganaron|vencedor\w*|recibe|recibi[oó]|'
                    r'galardon\w+|celebr[oó]|celebraron|celebrat|celebrad[ao]|tuvo lugar|ha acogido|'
                    r'acogi[oó]|participaron|ha organizado|edición finalizada|así fue|va tenir lloc|'
                    r'va començar|agencia|europa press|efe)\b',re.I)
CALL = re.compile(r'\b(?:inscr[ií]\w+|ap[uú]ntate|participa|tendrá lugar|se celebrará|'
                  r'celebraremos|tindrà lloc|ven los días|fecha del evento|fecha:)\b',re.I)
OFFICIAL = re.compile(r'(?:web (?:oficial|del (?:evento|concurso))|página oficial|'
                      r'más información|més informació|bases (?:legales|del concurso))',re.I)


def editorial(soup):
    """Conservar la prueba de la fecha editorial, también si se usa para fijar el año."""
    dates = {}
    nodes = soup.select(PUBLISHED)
    nodes.extend(node for node in soup.select('article h1 + div > ul > li:first-child')
                 if student.plain(node.parent).endswith(('minutos Noticias','minuto Noticias')))
    for node in nodes:
        if node.has_attr('itemprop') and node['itemprop']=='dateModified':continue
        value = node.get('content') or node.get('datetime') or student.plain(node)
        iso = descubrir.iso_day(value[:10])
        if not iso:
            iso = next((str(a) for _,a,b in ediciones.intervals(value) if a==b),None)
        if iso:dates[iso] = ediciones.Markup(str(node),'fecha de publicación')
    return dates


def published(soup):
    dates = editorial(soup)
    if len(dates)==1:return next(iter(dates))


def targets(url,body,title):
    for node in body.select('a[href]'):
        target = link(url,node['href'])
        if not target:continue
        label = student.plain(node)
        host = canales.normalized_host(target).split('.')[0]
        if (BRAND.search(host) or BRAND.search(label) or OFFICIAL.search(label)
                or len(host)>=5 and estilos.norm(host) in estilos.norm(title) and domain(url)!=domain(target)):
            yield target


def headline(soup,label=''):
    main = soup.select_one('main,[role=main]') or soup
    titles = [student.plain(h) for h in main.select('h1') if student.plain(h)]
    meta = soup.select_one('meta[property="og:title"]')
    og = meta.get('content','').strip() if meta else ''
    for t in titles:
        if t==label or t==og or og.startswith(t+' - ') or og.startswith(t+' | '):return t
    if len(set(titles))==1 and topic(titles[0]):return titles[0]
    primary = [h for h in main.select('article h1') if topic(student.plain(h))]
    if len(primary)==1 and not og:return student.plain(primary[0])
    if og:
        for h in main.select('h2,[itemprop=headline]'):
            if student.plain(h)==og:return og
        return re.split(r' [|–-] ',og)[0]
    if label:
        for h in main.select('h2,[itemprop=headline]'):
            if student.plain(h)==label:return label
    if len(set(titles))==1:return titles[0]
    if soup.title:return re.split(r' [|–] ',student.plain(soup.title))[0]
    return ''


def content(soup,title):
    """Un único artículo atribuible al titular. No sumar fichas de un listado."""
    main = soup.select_one('main,[role=main]') or soup.body or soup
    articles = [a for a in main.select('article') if not a.find_parent('article') and student.plain(a)]
    if not articles:return main
    if len(articles)==1:return articles[0]
    matches = [a for a in articles if any(student.plain(h)==title for h in a.select('h1,[itemprop=headline]'))]
    if len(matches)==1:return matches[0]


# Solo fechas gobernadas por una expresión de celebración. Una fecha suelta, incluso
# en un h1, una tarjeta, la fecha de modificación o una etiqueta time, no convoca.
CELEBRATES = re.compile(
    r'\b(?:se (?:celebra(?:rá|rà)?|desarrollará)|celebraremos|celebrará|tendrá lugar|tindrà lloc|'
    r'acogerá|ven los días|fechas?(?: del? (?:evento|concurso|celebración|taller|encuentro))?\s*:|cuándo\s*:|de este año\s*\(|'
    r'se convertirá,|gran final\s*:|(?:el|els) pr[oó]xim[oa]s?)'
    r'[^.;!?]{0,105}$',re.I)
WEEKDAYS = 'lunes martes miércoles jueves viernes sábado domingo'.split()
WEEKDAY = re.compile(r'\b('+'|'.join(WEEKDAYS)+r'),?\s*$',re.I)
SHORT_DATE = re.compile(r'(?<!\w)(?:'+evidencia.DAY+r'(?:'+evidencia.DE+evidencia.MONTH+r')?'
                        +evidencia.LINK+r')?'+evidencia.DM+r'(?!'+evidencia.YEAR_LINK+evidencia.YEAR+r')',re.I)


def schedule(text,day,proof):
    candidates = {}
    explicit = list(ediciones.intervals(text))
    spans = [m.span() for m in ediciones.INTERVAL.finditer(text)]
    if proof:
        anchor = date.fromisoformat(day)
        for m in SHORT_DATE.finditer(text):
            if any(a<=m.start()<b for a,b in spans):continue
            # Solo el próximo turno, con ancla editorial de la propia noticia.
            # Nunca completar por el año del reloj, el título o la URL.
            options = []
            for year in (anchor.year,anchor.year+1):
                try:a,b = evidencia.interval(m[0]+' de '+str(year))
                except ValueError:continue
                if 0<(a-anchor).days<=120:options.append((a,b))
            if len(options)==1:explicit.append((m,*options[0]))
    for m,a,b in explicit:
        left,right = ediciones.context(text,m)
        if re.search(r'\b(?:fase|final) nacional\b',left,re.I) and re.search(r'\b(?:fase local|sede occidental|fase regional)\b',text,re.I):continue
        if re.search(r'\b\d{1,2} (?:y|al) el $',left,re.I):continue
        cue = CELEBRATES.search(left)
        if not cue:continue
        if re.match(r'fechas?\s*:',cue[0],re.I) and not re.search(
                r'\b(?:horario|lugar|hora|sede|aula|inscripción|h\b|\d\d?:\d\d)',text[m.end():m.end()+90],re.I):continue
        if ediciones.EXCLUDE.search(cue[0]) or ediciones.PAST.search(left):continue
        if re.search(r'\b(?:actualizad[ao]|publicad[ao]|modificad[ao]|fecha de publicación)\s*:?\s*$',left,re.I):continue
        if re.search(r'\b(?:hasta|cierre|límite|publicaci[oó]n|actualizaci[oó]n|plazo|registro)\b',left,re.I):continue
        if ediciones.TENTATIVE.search(left) or ediciones.TENTATIVE.match(right.strip()):return
        if re.search(r'\b(?:inscri\w*|solicitudes|entrega de propuestas)\b',right[:22],re.I) and not cue[0].lower().startswith('fecha'):continue
        if weekday:=WEEKDAY.search(left):
            if WEEKDAYS.index(weekday[1].lower())!=a.weekday():return
        inferred = m.span() not in spans
        if inferred and not (WEEKDAY.search(left) or re.search(
                r'se celebrar[áà]|tendr[áa] lugar|tindrà lloc|acogerá|el próximo',left,re.I)):continue
        if re.match(r'el próximo',cue[0],re.I) and not re.search(
                r'celebr|desarrollar|acogerá|tendrá lugar',left+' '+right,re.I):continue
        when = cue[0]+m[0]
        key = str(a),str(b)
        if key not in candidates or not inferred:candidates[key] = when,inferred
    # Horas o jornadas del programa dentro de un único intervalo completo.
    if len(candidates)>1:
        candidates = {(a,b):v for (a,b),v in candidates.items()
                      if all(a<=x<=y<=b for x,y in candidates)}
    if len(candidates)!=1:return
    (start,end),(quote,inferred) = next(iter(candidates.items()))
    if start<=max(str(descubrir.today()),day or ''):return
    fields = dict(start=(start,quote),end=(end,quote))
    if inferred:fields['published'] = day,proof
    return start,end,fields


def notice(doc,day,label='',organizations=None):
    """La noticia misma debe convocar. No tomar fecha, sede ni destinatarios del índice."""
    url,original,soup = doc
    title = headline(soup,label)
    body = content(soup,title)
    if not body or not title or len(title)>165:return
    dates = editorial(soup)
    if len(dates)>1:return
    day = next(iter(dates),None) or day
    if day and day>str(descubrir.today()):return
    proof = dates.get(day)
    footer = [student.plain(f) for f in soup.select('footer,[role=contentinfo],[class$="-footer"]')]
    for node in body.select(PUBLISHED+',time:not([itemprop]),[itemprop=dateModified],.updated,.related,.sidebar,aside,form,nav,footer,[role=contentinfo],[class$="-footer"]'):
        node.decompose()
    text = student.plain(body)
    if (not topic(title) and not (TECH.search(title) and agg.MEETING.search(text[:300]))):return
    if (agg.CANCELLED.search(text) or ediciones.withdrawn({},text) or NOISE.search(title)
            or agg.REPORT.search(title) or REPORT.search(title) or REPORT.search(text[:210])
            or re.search(r'\b(?:EFE|Europa Press|agencia de noticias)\b',original,re.I)):return
    if re.search(r'\b(?:multisede|multicampus|varias sedes|h[ií]brid[oa]|dos sesiones|curso de pago|'
                 r'(?:precio|coste|tarifa|matrícula|inscripción)\b[^.]{0,20}[1-9]\d*\s*(?:€|euros))',text,re.I):return
    if re.search(r'\bcurso\b',title,re.I) and not re.search(r'gratuit[ao]|sin coste',text,re.I):return
    if agg.structured(soup,url)[0]:
        result = agg.extract(doc)
        if result and not result[2] and result[0]['start']>max(day or '',str(descubrir.today())):
            item,fields,_ = result
            item['occurrence'] = item['url']
            fields['occurrence'] = fields['url']
            return result
        return
    scope = agg.news_scope(body,text,organizations or {})
    if not scope:return
    dates = schedule(text,day,proof)
    if not dates:return
    start,end,fields = dates
    # Una etiqueta que contradice la fecha de celebración obliga a revisar.
    for attr,expected in (('startDate',start),('endDate',end)):
        for node in body.select(f'[itemprop="{attr}"]'):
            typed = descubrir.iso_day(node.get('datetime') or node.get('content'))
            if typed and typed!=expected:return
    place = agg.news_place(url,title,text,body,footer,scope)
    if not place:return
    city,location = place
    category = panorama.category(title)
    name_quote = title
    if title not in original:
        meta = soup.select_one('meta[property="og:title"]')
        if not meta or title not in meta.get('content',''):return
        name_quote = ediciones.Markup(str(meta),'og:title')
    citation = name_quote
    if re.search(r'\bolimp[ií]ada\b',title,re.I):category = 'Competiciones'
    elif BRAND.search(title) and not panorama.CTF.search(title):category = 'Hackathons'
    if category=='Conferencias' and (workshop:=re.search(r'\btaller\b',text[:220],re.I)):
        category,citation = 'Talleres',workshop[0]
    item = dict(name=title,url=url,type=category,city=city,start=start,end=end,occurrence=url)
    if 'modality' in location:item['modality']=location['modality'][0]
    ref = url,ediciones.Markup(url,'URL final')
    fields.update(scope)
    fields.update(location)
    fields.update(name=(title,name_quote),url=ref,type=(category,citation),occurrence=ref)
    return item,fields,[]


def save(c,doc,result,blocked):
    if not result or result[2]:return 'discarded'
    item = result[0]
    if not allowed(item['url']):return 'discarded'
    return agg.save(c,doc,result,blocked)


def setup(c):
    c.execute("""CREATE TABLE IF NOT EXISTS news_pages(
        key TEXT PRIMARY KEY,url TEXT NOT NULL,kind TEXT NOT NULL,parent TEXT,depth INTEGER NOT NULL,
        title TEXT,published TEXT,seen TEXT NOT NULL,last_read TEXT,next_read TEXT,
        result TEXT,failures INTEGER NOT NULL DEFAULT 0)""")
    c.execute('CREATE INDEX IF NOT EXISTS news_due ON news_pages(kind,next_read)')


def enqueue(c,url,kind,parent=None,depth=0,title='',day=None):
    if not allowed(url):return
    c.execute("""INSERT INTO news_pages(key,url,kind,parent,depth,title,published,seen,next_read)
        VALUES(?,?,?,?,?,?,?,?,?) ON CONFLICT(key) DO UPDATE SET seen=excluded.seen,
        published=coalesce(news_pages.published,excluded.published)""",
        (canales.canonical(url),url,kind,parent,depth,title[:240],day,student.now(),student.now()))


def index(c,row,url,raw,maps):
    kind = row['kind']
    if kind=='home':
        for k,target in channels(url,raw,maps).items():
            enqueue(c,target,k,url)
        if row['depth']<2:
            for target in list(dict.fromkeys(centres(url,raw)))[:5]:
                enqueue(c,target,'home',url,row['depth']+1)
    count = 0
    for child,href,label,day in entries(kind,url,raw):
        if child=='article' and (not label or len(label)>350 or not (topic(label)
                or re.search(r'/eventos?/',href or '') and TECH.search(label) and not NOISE.search(label))):continue
        if not (target:=link(url,href)) or domain(url)!=domain(target):continue
        if child!='article' and row['depth']>=2:continue
        if day:day = descubrir.iso_day(day[:10])
        if day and day<str(descubrir.today()-timedelta(days=400)):continue
        if child=='article':
            if any(int(y)<descubrir.today().year-1 for y in re.findall(r'\b20\d\d\b',label)):continue
            count += 1
            if count>30 and not (PRIORITY.search(label) or BRAND.search(label)):continue
            if count>80:continue
        enqueue(c,target,child,url,row['depth']+1,label,day)
    return 'index'


def detail(c,row,doc,blocked):
    url,text,soup = doc
    if canales.canonical(url) in blocked:return 'duplicate'
    for node in soup.select('nav,aside,.related,.sidebar,.breadcrumb,[role=navigation]'):
        node.decompose()
    title = headline(soup,row['title'])
    stamps = editorial(soup)
    if len(stamps)>1:return 'discarded'
    day = next(iter(stamps),None) or row['published']
    if row['kind']=='article':
        c.execute('UPDATE news_pages SET published=? WHERE key=?',(day,row['key']))
    # Al reconstruir una fecha anterior a la captura, la presencia en la cola no prueba antigüedad.
    captured = datetime.fromisoformat(student.now()).astimezone(ZoneInfo('Europe/Madrid')).date()
    historical = captured>descubrir.today()
    if historical and (not day or day>str(descubrir.today())):return 'discarded'
    if row['kind']=='article':
        body = content(soup,title)
        if not body:return 'discarded'
        # Los enlaces de un anuncio posterior solo son pistas, no fuentes anticipadas.
        sites = list(dict.fromkeys(targets(url,body,title)))[:3]
        for target in sites:enqueue(c,target,'series',url,0,title)
        if day and day>str(descubrir.today()):return 'lead' if sites else 'discarded'
        organizations = agg.verified_organizations(c) if body.select_one('a[href^="https://"]') else {}
        result = save(c,doc,notice(doc,day,row['title'],organizations),blocked)
        return 'lead' if sites and result=='discarded' else result

    if day and day>str(descubrir.today()):return 'discarded'
    for node in soup.select('footer'):node.decompose()
    # Una pista privada no ocupa turno en event_series. La promoción la hace
    # ediciones.learn solo cuando la ficha tiene evidencia y pasa el deduplicador.
    name = ediciones.series_name(title)
    if not topic(name) and soup.title:
        name = ediciones.series_name(student.plain(soup.title).split(' | ')[0].split(' · ')[0])
    if not name or len(name)>165 or not topic(name):return 'discarded'
    if row['depth'] and canales.title_key(row['title'])!=canales.title_key(name):return 'discarded'
    src = dict(name=name)
    if not ediciones.official(src,doc,row['url']):return 'discarded'
    if row['depth']<2 and not agg.CANCELLED.search(text) and (found:=ediciones.edition_link(src,doc)):
        if target:=link(url,found[0]):enqueue(c,target,'series',url,row['depth']+1,name)
    if (REPORT.search(title+' '+student.plain(soup)[:360]) or agg.REPORT.search(title)
            or re.search(r'\b(?:EFE|Europa Press|agencia de noticias)\b',text,re.I)):return 'waiting'
    return save(c,doc,agg.extract(doc),blocked)


def blocked_urls(c,config):
    urls = {canales.canonical(row['url']) for k in ('events','agendas','agregadores')
            for row in config.get(k,[]) if row.get('url')}
    for query in ("""SELECT root_url FROM event_series UNION SELECT edition_url FROM event_series""",
                  """SELECT source_url FROM events WHERE status='active' AND
                      (organization_id IS NOT NULL OR json_extract(payload,'$.seriesId') IS NOT NULL)
                      AND NOT EXISTS (SELECT 1 FROM news_pages p WHERE p.url=events.source_url
                                      AND p.kind='article' AND p.result IN ('verified','doubt'))"""):
        urls.update(canales.canonical(r[0]) for r in c.execute(query) if r[0])
    if c.execute("SELECT 1 FROM sqlite_master WHERE name='aggregate_pages'").fetchone():
        for u, in c.execute("SELECT url FROM aggregate_pages WHERE kind='news'"):
            enqueue(c,u,'article')
        urls.update(r[0] for r in c.execute("SELECT key FROM aggregate_pages WHERE kind IN ('official','campus')"))
    return urls


def select(c,blocked):
    totals = Counter()
    for kind,n in c.execute('SELECT kind,count(*) FROM news_pages GROUP BY kind'):
        totals[kind if kind in QUOTAS else 'index'] += n
    periods = dict(home=turnos.GOALS['portadas'],index=turnos.GOALS['noticias']-turnos.HOURS,
                   article=turnos.GOALS['convocatorias'],series=14*24)
    budget = {k:turnos.quota(totals[k],periods[k],v) for k,v in QUOTAS.items()}
    # Las revisiones activas van primero. Después, el turno más antiguo, incluidos
    # intentos fallidos. En noticias nuevas importa el tipo y luego la fecha editorial.
    # El año del titular solo desempata pistas sin fecha, nunca acredita una edición.
    def priority(label):
        return int(bool(BRAND.search(label or '') or PRIORITY.search(label or '')))
    c.create_function('news_priority',1,priority)
    rows = c.execute("""SELECT * FROM news_pages WHERE next_read IS NULL OR next_read<=?
        ORDER BY coalesce(result IN ('verified','doubt'),0) DESC,
        CASE WHEN last_read IS NULL AND kind='article' THEN news_priority(title) END DESC,
        CASE WHEN last_read IS NULL AND kind='article' THEN published END DESC,
        CASE WHEN last_read IS NULL AND kind='article' AND published IS NULL
             THEN (title LIKE ? OR title LIKE ?) END DESC,next_read,key""",
             (student.now(),f'%{descubrir.today().year}%',f'%{descubrir.today().year+1}%'))
    due = []
    urgent = Counter()
    domains = Counter()
    for r in rows:
        row = dict(r)
        if row['key'] in blocked or not allowed(row['url']):continue
        k = row['kind'] if row['kind'] in budget else 'index'
        host = domain(row['url'])
        # Un artículo descubierto en un índice y una revisión publicada no
        # esperan detrás de una importación de archivo o del redescubrimiento.
        if (row['result'] in ('verified','doubt') or k=='index' and row['failures'] or
                k=='article' and row['parent'] and not row['last_read']):
            urgent[host] += 1
            budget[k] += 1
        if k=='index' and row['parent']:domains[host] += 1
        due.append(row)
    counts = Counter()
    due.sort(key=lambda r:not (r['result'] in ('verified','doubt') or
                                r['kind']=='article' and r['parent'] and not r['last_read']))
    for row in turnos.alternate(due,turnos.campus):
        k = row['kind'] if row['kind'] in budget else 'index'
        host = domain(row['url'])
        cap = turnos.quota(domains[host],turnos.window('noticias'),PER_DOMAIN)+urgent[host]
        if not budget[k] or counts[host]>=cap:continue
        counts[host] += 1
        budget[k] -= 1
        yield row


def read(row):
    raw,url = estilos.fetch(row['url'],binary=True,allow=allowed)
    if domain(url)!=domain(row['url']):raise ValueError('Traslado sin verificar')
    maps = estilos.policy(estilos.host(url)).site_maps() if row['kind']=='home' else ()
    if row['kind'] not in ('wp','map','rss'):
        if len(raw)>1000000:raise ValueError('HTML demasiado grande')
        raw = BeautifulSoup(raw.decode('utf-8','replace'),'html.parser')
    return url,raw,maps


def process(c,row,page,blocked):
    url,raw,maps = page
    if row['kind'] not in ('article','series'):return index(c,row,url,raw,maps)
    doc = url,student.plain(raw),raw
    try:result = detail(c,row,doc,blocked)
    except ediciones.Conflict:result = 'discarded'
    if result in ('discarded','waiting','lead') and row['result'] in ('verified','doubt'):
        return agg.doubt(c,row,doc,result)
    return result


def refresh(c,config):
    if not config.get('noticias'):return
    started = monotonic()
    setup(c)
    now = datetime.fromisoformat(student.now())
    c.execute("""DELETE FROM news_pages WHERE julianday(seen)<julianday(?)-CASE kind
        WHEN 'series' THEN 500 ELSE 45 END AND last_read IS NOT NULL AND NOT EXISTS
        (SELECT 1 FROM events WHERE status='active' AND source_url=news_pages.url)""",(student.now(),))
    for root in config['noticias']:
        enqueue(c,root['url'],'home')
        for kind,url in root.get('channels',{}).items():
            enqueue(c,url,kind,root['url'])
    blocked = blocked_urls(c,config)
    blocked.update(canales.canonical(url) for url, in c.execute('SELECT url FROM attempts'))
    # Acortar también los plazos del plan anterior en bases existentes.
    c.execute("""UPDATE news_pages SET next_read=? WHERE kind NOT IN ('home','archive','article','series')
        AND julianday(last_read)<=julianday(?)-0.75 AND next_read>? AND failures=0""",
        (student.now(),student.now(),student.now()))
    rows = list(select(c,blocked))
    c.commit()
    stats = Counter(reads=0)
    for row,page in turnos.read(rows,read):
        stats['reads'] += 1
        c.execute('SAVEPOINT news')
        kind = row['kind']
        via = 'portadas' if kind=='home' else 'convocatorias' if kind in ('article','series') else 'noticias'
        quiet = 0
        try:
            if isinstance(page,Exception):raise page
            fingerprint = turnos.digest((page[0],page[1],None))
            before = c.total_changes
            if row['result']=='discarded' and turnos.discarded(c,via,row['url'],fingerprint):
                result = 'discarded'
                stats['unchanged'] += 1
            else:
                result = process(c,row,page,blocked)
            productive = (c.total_changes>before if result=='index' else result=='verified')
            quiet = turnos.observe(c,via,row['url'],student.now(),productive,fingerprint)
        except Exception:
            c.execute('ROLLBACK TO news')
            result = 'failed'
        finally:c.execute('RELEASE news')
        stats[result] += 1
        failures = row['failures']+1 if result=='failed' else 0
        hours = {'home':turnos.window('portadas'),'article':90*24,'series':14*24,'archive':60*24}.get(
            kind,turnos.window('noticias') if quiet else 12)
        if result in ('verified','doubt','withdrawn'):hours = turnos.window('convocatorias')
        if failures:hours = min(24*7,turnos.HOURS*2**max(0,min(6,failures-2)))
        c.execute("""UPDATE news_pages SET last_read=?,next_read=?,failures=?,result=? WHERE key=?""",
                  (student.now(),(now+timedelta(hours=hours)).isoformat(),failures,result,row['key']))
        c.commit()
    stats['seconds'] = round(monotonic()-started,2)
    operacion.store(c,'noticias',stats)
    return dict(stats)
