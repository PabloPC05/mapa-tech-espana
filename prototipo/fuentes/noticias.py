"""Prensa universitaria. Un índice solo propone URL, nunca datos de una ficha."""
from collections import Counter
from concurrent.futures import ThreadPoolExecutor, wait
from datetime import datetime, timedelta
from email.utils import parsedate_to_datetime
from html import unescape
from time import monotonic
import json
import re
from urllib.parse import unquote, urlsplit

from bs4 import BeautifulSoup
from defusedxml import ElementTree

import agregadores as agg
import canales
import descubrir
import ediciones
import estilos
import geografia
import operacion
import panorama
import student

# Una sola tanda. Cada etapa conserva su cupo aunque se llene otra cola.
QUOTAS = {'home': 8, 'index': 24, 'article': 32, 'series': 8}
PER_DOMAIN = 3
TIMEOUT = 35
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


def topic(label):
    return (BRAND.search(label) or agg.campus_topic(label) or agg.relevant(label)
            or re.search(r'\bjornadas de formaci[oó]n\b',label,re.I)
            or TECH.search(label) and (agg.MEETING.search(label) or re.search(
                r'práctic|estudiant|alumn|reptes|retos|jornad|taller|\bIA\b',label,re.I)))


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
            for _ in range(2):
                last = end-timedelta(days=1)
                end = last.replace(day=1)
                yield 'archive',href[:m.start()]+m[1]+str(end)+'&final='+str(last),'',None
        if kind=='html' and ('next' in node.get('rel',[]) or re.match(r'^(siguiente|següent|seguinte)\b',label,re.I)):
            yield 'archive',href,'',None
        if not node.find_parent(['nav','footer']):yield 'article',href,label,None


PUBLISHED = ('[property="article:published_time"],[itemprop=datePublished],time.published,'
             '.field--name-created,.data_article,.data:has(.dia):has(.any)')
REPORT = re.compile(r'\b(?:premio (?:a|para)|premio recibido|guany\w+|gan[óa]|ganaron|vencedor\w*|recibe|recibi[oó]|'
                    r'galardon\w+|celebr[oó]|celebraron|celebrat|celebrad[ao]|tuvo lugar|ha acogido|'
                    r'acogi[oó]|participaron|ha organizado|edición finalizada|así fue|va tenir lloc|'
                    r'va començar|agencia|europa press|efe|ep)\b',re.I)
CALL = re.compile(r'\b(?:inscr[ií]\w+|ap[uú]ntate|participa|tendrá lugar|se celebrará|'
                  r'celebraremos|tindrà lloc|ven los días|fecha del evento|fecha:)\b',re.I)
OFFICIAL = re.compile(r'(?:web (?:oficial|del (?:evento|concurso))|página oficial|'
                      r'más información|més informació|bases (?:legales|del concurso))',re.I)


def published(soup):
    """Fecha editorial explícita. Ni el slug, ni la modificación, ni un time genérico."""
    dates = set()
    for node in soup.select(PUBLISHED):
        value = node.get('content') or node.get('datetime') or student.plain(node)
        if iso:=descubrir.iso_day(value[:10]):dates.add(iso)
        elif m:=re.search(r'\b(\d\d)/(\d\d)/(20\d\d)\b',value):
            if iso:=descubrir.iso_day(f'{m[3]}-{m[2]}-{m[1]}'):dates.add(iso)
        else:
            for _,a,b in ediciones.intervals(value):
                if a==b:dates.add(str(a))
    for node in soup.select('article h1 + div > ul > li:first-child'):
        if student.plain(node.parent).endswith('minutos Noticias'):
            for _,a,b in ediciones.intervals(student.plain(node)):
                if a==b:dates.add(str(a))
    if len(dates)==1:return dates.pop()


def targets(url,body,title):
    for node in body.select('a[href]'):
        target = link(url,node['href'])
        if not target:continue
        label = student.plain(node)
        host = canales.normalized_host(target).split('.')[0]
        if (BRAND.search(host) or BRAND.search(label) or OFFICIAL.search(label)
                or len(host)>=5 and estilos.norm(host) in estilos.norm(title) and domain(url)!=domain(target)):
            yield target


def headline(soup):
    h = soup.select_one('h1')
    if not h:
        h = soup.select_one('meta[property="og:title"]')
        if h:return h.get('content','').split(' | ')[0].split(' - ')[0]
        h = soup.title
    return student.plain(h) if h else ''


def notice(doc,day):
    """La noticia misma debe convocar. No tomar fecha, sede ni destinatarios del índice."""
    url,_,soup = doc
    title = headline(soup)
    body = soup.find('article') or soup.find('main') or soup.body or soup
    if day and day>str(descubrir.today()):return
    if not title or len(title)>165 or not topic(title) or len(soup.select('article'))>1:return
    if not soup.select_one('h1') or len(soup.select('h1'))>1:return
    for node in body.select(PUBLISHED+',time:not([itemprop]),.related,.sidebar,aside,form'):
        node.decompose()
    text = student.plain(body)
    if (not CALL.search(text) or agg.CANCELLED.search(text) or ediciones.withdrawn({},text)
            or agg.REPORT.search(title) or REPORT.search(title) or re.search(r'\bpremi[os]',title,re.I) or REPORT.search(text[:210])
            or re.search(r'\b(?:EFE|Europa Press|agencia de noticias)\b',doc[1],re.I)):return
    if not (quote:=ediciones.audience(text)):return
    if re.search(r'\b(?:multisede|varias sedes|h[ií]brid[oa]|dos sesiones)\b',text,re.I):return
    if agg.structured(soup,url)[0]:
        result = agg.extract(doc)
        if result and not result[2] and result[0]['start']>max(day or '',str(descubrir.today())):
            item,fields,_ = result
            item['occurrence'] = item['url']
            fields['occurrence'] = fields['url']
            return result
        return
    dates = ediciones.schedule({},text,body,None)
    if not dates or not (d:=dates[0]).start or d.start<=max(str(descubrir.today()),day or ''):return
    # Una fecha puede repetirse en la cabecera y bajo «Fecha del evento».
    # Exigir la mención rotulada que coincide con la única fecha no ambigua.
    for m,a,b in ediciones.intervals(text):
        if (str(a),str(b))!=(d.start,d.end):continue
        left,_ = ediciones.context(text,m)
        if re.search(r'(?:se celebrará|tendrá lugar|tindrà lloc|ven los días|fecha(?: del evento)?\s*:)'
                     r'[^.;!?]{0,40}$',left,re.I) and not ediciones.EXCLUDE.search(left):
            when = m[0]
            break
    else:return
    place = agg.place(text,body,None)
    # Sede rotulada con municipio al final de la dirección o del nombre del campus.
    cities = {}
    for m in re.finditer(r'(?:¿Dónde\?|Lugar:|Sede:)\s+.{1,95}?(?:, |Campus de )'
                         r'(?:Campus de )?([A-ZÁÉÍÓÚ][\wÀ-ÿ -]{2,36}?)(?=\)|[.;]| Inscripci| Horario|$)',text):
        if city:=geografia.CITY_KEYS.get(estilos.norm(m[1])):cities[city]=m[0]
    if cities:
        city = ediciones.unique(cities,'ambiguous_location')
        if place and place[0]!=city:return
        if not place:place = city,dict(city=(city,cities[city]))
    if not place:return
    city,fields = place
    category,citation = panorama.category(title),title
    if category=='Conferencias' and (workshop:=re.search(r'\btaller\b',text[:220],re.I)):
        category,citation = 'Talleres',workshop[0]
    item = dict(name=title,url=url,type=category,city=city,start=d.start,end=d.end,occurrence=url)
    if not city:item['modality']='online'
    ref = url,ediciones.Markup(url,'URL final')
    fields.update(name=(title,title),url=ref,type=(category,citation),
                  eligibility=('audience',quote),start=(d.start,when),end=(d.end,when),occurrence=ref)
    return item,fields,[]


def save(c,doc,result,blocked):
    if not result or result[2]:return 'discarded'
    item = result[0]
    if not allowed(item['url']):return 'discarded'
    for old in c.execute("""SELECT name,source_url,json_extract(payload,'$.city') city FROM events
                            WHERE start=?""",(item['start'],)):
        if (old['city']==item.get('city') and canales.title_key(old['name'])==canales.title_key(item['name'])
                and canales.canonical(old['source_url'])!=canales.canonical(item['url'])):return 'duplicate'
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
        if child=='article' and (not label or len(label)>350 or not topic(label)):continue
        if not (target:=link(url,href)) or domain(url)!=domain(target):continue
        if child!='article' and row['depth']>=2:continue
        if day:day = descubrir.iso_day(day[:10])
        if day and day<str(descubrir.today()-timedelta(days=400)):continue
        if child=='article':
            if any(int(y)<descubrir.today().year-1 for y in re.findall(r'\b20\d\d\b',label)):continue
            count += 1
            if count>30:continue
        enqueue(c,target,child,url,row['depth']+1,label,day)
    return 'index'


def detail(c,row,doc,blocked):
    url,text,soup = doc
    if canales.canonical(url) in blocked:return 'duplicate'
    for node in soup.select('nav,footer,aside,.related,.sidebar,.breadcrumb,[role=navigation]'):
        node.decompose()
    title = headline(soup)
    if row['kind']=='article':
        day = published(soup) or row['published']
        c.execute('UPDATE news_pages SET published=? WHERE key=?',(day,row['key']))
        body = soup.find('article') or soup.find('main') or soup.body or soup
        sites = list(dict.fromkeys(targets(url,body,title)))[:3]
        if sites:
            for target in sites:enqueue(c,target,'series',url,0,title)
        # La noticia puede ser también la convocatoria. El enlace no la sustituye.
        result = save(c,doc,notice(doc,day),blocked)
        return 'lead' if sites and result=='discarded' else result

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
                      (organization_id IS NOT NULL OR json_extract(payload,'$.seriesId') IS NOT NULL)"""):
        urls.update(canales.canonical(r[0]) for r in c.execute(query) if r[0])
    if c.execute("SELECT 1 FROM sqlite_master WHERE name='aggregate_pages'").fetchone():
        for u, in c.execute("SELECT url FROM aggregate_pages WHERE kind='news'"):
            enqueue(c,u,'article')
        urls.update(r[0] for r in c.execute("SELECT key FROM aggregate_pages WHERE kind IN ('official','campus')"))
    return urls


def select(c,blocked):
    counts = Counter()
    budget = QUOTAS.copy()
    # Las revisiones activas van primero. Después, el turno más antiguo, incluidos
    # intentos fallidos. Entre las noticias sin leer va delante la más reciente, porque
    # es la que puede convocar algo futuro. Las leídas ya no compiten hasta su plazo.
    for row in c.execute("""SELECT * FROM news_pages WHERE next_read IS NULL OR next_read<=?
        ORDER BY coalesce(result IN ('verified','doubt'),0) DESC,
        CASE WHEN last_read IS NULL AND kind='article' THEN published END DESC,next_read,key""",(student.now(),)):
        k = row['kind'] if row['kind'] in budget else 'index'
        if not budget[k] or row['key'] in blocked:continue
        host = domain(row['url'])
        if counts[host]>=PER_DOMAIN or not allowed(row['url']):continue
        counts[host] += 1
        budget[k] -= 1
        yield dict(row)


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
        WHEN 'series' THEN 500 ELSE 120 END AND result NOT IN ('verified','doubt')""",(student.now(),))
    for root in config['noticias']:
        enqueue(c,root['url'],'home')
        for kind,url in root.get('channels',{}).items():
            enqueue(c,url,kind,root['url'])
    blocked = blocked_urls(c,config)
    blocked.update(canales.canonical(url) for url, in c.execute('SELECT url FROM attempts'))
    rows = list(select(c,blocked))
    stats = Counter(reads=len(rows))
    pool = ThreadPoolExecutor(12)
    try:
        tasks = [pool.submit(read,row) for row in rows]
        done,_ = wait(tasks,timeout=TIMEOUT)
    finally:
        pool.shutdown(wait=False,cancel_futures=True)
    for row,task in zip(rows,tasks):
        if monotonic()-started>50:break
        c.execute('SAVEPOINT news')
        try:
            if task not in done:raise TimeoutError()
            result = process(c,row,task.result(),blocked)
        except Exception:
            c.execute('ROLLBACK TO news')
            result = 'failed'
        finally:c.execute('RELEASE news')
        stats[result] += 1
        failures = row['failures']+1 if result=='failed' else 0
        days = {'home':30,'article':90,'series':14,'archive':60,'map':14}.get(row['kind'],3)
        if row['kind']=='wp' and '&search=' in row['url']:days = 60
        if result in ('verified','doubt','withdrawn'):days = 1
        if failures:days = min(30,2**min(5,failures))
        c.execute("""UPDATE news_pages SET last_read=?,next_read=?,failures=?,result=? WHERE key=?""",
                  (student.now(),(now+timedelta(days=days)).isoformat(),failures,result,row['key']))
    stats['seconds'] = round(monotonic()-started,2)
    operacion.store(c,'noticias',stats)
    return dict(stats)
