"""Prensa universitaria. Un índice solo propone URL, nunca datos de una ficha."""
from collections import Counter
import turnos
from datetime import date, datetime, timedelta
from email.utils import parsedate_to_datetime
from functools import lru_cache
from html import unescape
from pathlib import Path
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
import prosa
import student

# Mínimos para absorber ráfagas pequeñas. El censo fija el cupo en régimen.
QUOTAS = {'home': 8, 'index': 24, 'article': 32, 'series': 8}
PER_DOMAIN = 3
TIMEOUT = 35
INDEX = re.compile(r'\b(?:not[ií]ci[ae]s|actuali[dt]a[dt]e?|novas|news|agenda|axenda|eventos|xornal|diario digital|avisos|actividades|actualitat|'
                   r'sala de pre[nm]sa|rss|novedades|novetats)\b',re.I)
DIRECTORY = re.compile(
    r'^(?:ver (?:todos )?los )?(?:(?:centros|centres)(?: docentes| propios| universitarios| de estudios)?|'
    r'(?:escuelas|escolas|escoles|facultades|facultats|schools|faculties)(?:$| (?:y|i|e|and|de la)\b.*)|'
    r'(?:centros|centres|departaments|departamentos) (?:y|i|e) (?:escuelas|escolas|facultades|facultats).*)$',re.I)
SCHOOL = re.compile(r'^(?:(?:escuela|escola|facultade?|facultat|school|faculty|centre|centro)\b|'
                    r'e[. ]?t[. ]?s[. ]?i|eps\b|e[. ]?p[. ]?s[. ]|e[. ]?t[. ]?s[. ]|'
                    r'\w+ (?:escuela|school|eskola|fakultatea)\b)',re.I)
FIELD = re.compile(r'inform[áàa]ti|comput|teleco|industri|polit[eéè]cn|matem[áàa]ti|tecnolog|'
                   r'tecnolox|enginyeria|ingenier[ií]a|enxe[ñn]ar|engineering|ingeniaritza|'
                   r'cienci[ae]s$|ciències$|econ[oóò]mi|empres|negocios|business|estad[ií]sti',re.I)
UNIT = re.compile(r'^(?:[\w-]*empr(?:en|èn)\w*|(?:oficina|centro|unidad|club|servicio|programa|'
                  r'empleo|empleabilidad|innovación|prácticas|\w{2,9}) [^./]{0,40}empr[éeè]n\w*|'
                  r'(?:\w+ )?(?:joven|jove|preuniversitari[oa]s?)|entrepreneurship)\b',re.I)
CENTRE = re.compile(r'^(?:c[áà]tedras?$|c[áà]tedra[s]? (?:de )?(?:ciber|inform|tecnol|inteligencia)|'
                    r'(?:web del )?par(?:que|c) cient.fic|centros? de investigaci.n|centro .*\bTIC\b)',re.I)
WEBSITE = re.compile(r'^(?:ir a (?:la )?|visitar |acceder a )?(?:p[áà]g(?:ina)?\.? |sitio |lloc )?web'
                     r'(?: oficial)?(?: (?:del?|de la|do|da) (?:centro|centre|escuela|escola|facultad|facultat|facultade))?$',re.I)
BRAND = re.compile(r'\b(?:\w*hack\w*|(?:data|idea|innova|code|game)th[oó]n|ctfs?|capture the flag|game ?jam|datat[oó]n)\b',re.I)
TECH = re.compile(r'\b(?:ia|ai|ciberseguridad|ciberseguretat|inform[áàa]tica|programaci[oó]n|'
                  r'rob[oó]tica|robots?|videojuegos|telecomunicaciones|inteligencia artificial)\b',re.I)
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


FORMATS = re.compile(r'\b(?:clase abierta|programa|bootcamp|desafío|ciclo|taller|competición)\b',re.I)
INNOVATION = re.compile(r'\b(?:emprendimiento|design thinking|innovación tecnológica|hackath?[oó]n)\b',re.I)


def topic(label):
    if NOISE.search(label) or REPORT.search(label) or agg.REPORT.search(label):return False
    return (BRAND.search(label) or agg.relevant(label) or agg.campus_topic(label) or
            re.search(r'\b(?:jornadas de formaci[oó]n|robotics challenge|cyber day|[a-z]+jam|(?:agent|software) engineering)\b',label,re.I)
            or (TECH.search(label) or agg.CAMPUS_TECH.search(label) or descubrir.COMPUTING_TITLE.search(label))
            and (PRIORITY.search(label) or agg.MEETING.search(label) or FORMATS.search(label))
            or re.search(r'\b(?:\w{4,}at[oó]n universitario|programa [^.;]{0,40}digitales|emprendimiento (?:innovador|disruptivo))\b',label,re.I))


@lru_cache(maxsize=1)
def campuses():
    rows = json.loads(Path(__file__).with_name('universidades.json').read_text(encoding='utf-8'))
    return {d:row['domains'][0] for row in rows for d in row['domains']}


def related(base,url):
    # Parejas .gal/.es y .cat/.es del censo, nunca por parecido de nombre.
    owners = campuses()
    a,b = domain(base),domain(url)
    return owners.get(a,a)==owners.get(b,b)


def channels(base,soup,maps=()):
    """Portada → canales anunciados. Una sola página de cada formato por centro."""
    options = {}
    scores = {}
    for node in soup.select('link[href]'):
        rel = node.get('rel',[])
        url = link(base,node['href'])
        if not url or not related(base,url):continue
        if 'alternate' in rel and re.search(r'(rss|atom)\+xml',node.get('type','')):
            if not re.search('comment|comentari',url,re.I):options.setdefault('rss',url)
        if 'https://api.w.org/' in rel and url.endswith('/wp-json/'):
            options['wp'] = url+'wp/v2/posts?_fields=link,date,title&per_page=100'
            options['map'] = url[:-len('wp-json/')]+'wp-sitemap.xml'
    for href in sorted(maps or (), key=lambda x:not INDEX.search(x)):
        if (url:=link(base,href)) and related(base,url):
            options['map'] = url
            break
    for node in soup.select('a[href]'):
        label = student.plain(node) or node.get('title','') or node['href'].strip('/').split('/')[-1].replace('-',' ')
        if re.fullmatch(r'(?:ver|leer|mostrar)(?: todas?| más| [＋+])',label,re.I):
            label = node['href'].strip('/').split('/')[-1].replace('-',' ')
        if len(label)>46 or not INDEX.search(label):continue
        if re.search(r'cultural|deportiv|doctorado|alquiler|investigaci[oó]n|internacional|memoria|registro|reserva',label,re.I):continue
        url = link(base,node['href'])
        if not url or not related(base,url) or re.search(r'\d{4}/|\b20\d\d\b',label):continue
        if re.search(r'/tags?/|/noticia/[^/]+|protocolo-|[?&]date=|/internacional/|/investigacion/|/reserva-|/memoria-',url):continue
        if re.search(r'\.(?:xml|rss)$|/feed/$',url):options.setdefault('rss',url)
        else:
            kind = 'agenda' if re.search('agenda|axenda|eventos|actividades',label,re.I) else 'html'
            # Dar preferencia al archivo completo frente a subsecciones del menú.
            score = int(bool(re.fullmatch(r'noticias|notícies|novas|agenda|axenda|eventos|actividades',label,re.I)))
            if re.search(r'^(?:ver tod|todas las|más noticias|més notícies|arxiu|archivo|as novas)',label,re.I):score = 2
            if score>scores.get(kind,-1):
                options[kind],scores[kind] = url,score
    return options


def branches(base,soup,role=''):
    """Portada → directorio → ficha de centro → web propia. Cada salto conserva su origen."""
    for node in soup.select('a[href]'):
        label = student.plain(node) or node.get('title','')
        if not label and (img:=node.find('img')):label = img.get('alt','')
        if not label and role=='directory' and node.get('href'):
            # Hay directorios enteros de imágenes sin texto ni atributo alt.
            label = unquote(node['href'].split('?')[0].rstrip('/').split('/')[-1]).replace('-',' ')
        if not label or len(label)>145:continue
        url = link(base,node['href'])
        if not url or not related(base,url):continue
        if re.search(r'/(?:20\d\d|grados|titulaciones|fps|departamento-[^/]+|masters?|masteres|doctorado|masters-y-postgrados|noticias?)(?:/|$)',url,re.I):continue
        if role in ('school','site'):
            if role=='school' and (WEBSITE.fullmatch(label) or (label.startswith(('http://','https://','www.'))
                    and estilos.host(url) in label and not urlsplit(url).path.strip('/'))):
                yield 'site',url
            elif label.lower() in ('español','castellano','castellà','castelán') and '/es/' in url and '/es/' not in base:
                yield 'site',url
            continue
        if re.search(r'\b(?:forestal|minas|agr[oó]nom|naval|edificación|caminos|aeroespacial|aeronáutica|agraria)\w*',label,re.I) and not re.search('industr|inform|teleco|polit.cn',label,re.I):continue
        if DIRECTORY.match(label):yield 'directory',url
        elif not role and re.fullmatch(r'organización|organització|organización académica|estructura académica',label,re.I):
            yield 'structure',url
        elif (SCHOOL.match(label) or role=='directory' and re.match(
                r'^(?:informática|ingeniería|matemáticas|telecomunicaciones|industrial|ciencias)\b',label,re.I)) and FIELD.search(label):
            yield 'school',url
        elif domain(base) in campuses() and UNIT.search(label) and len(label)<65:
            yield 'school',url
        elif not role and CENTRE.search(label):yield 'centre',url


def centres(base,soup):
    for _,url in branches(base,soup):yield url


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
            news = [x for x in urls if re.search(r'notici|news|post-|event|sitemap-post|activida',x,re.I)
                    and not re.search(r'/(?:va|en)/|posts-(?:page|attachment|tarjeta|consulta|lana_download)-',x)]
            # WordPress intercala páginas, adjuntos y tipos propios después de los posts.
            picks = (news or urls)[-4:]
            posts = [x for x in news if 'posts-post-' in x]
            if posts and posts[-1] not in picks:picks[0] = posts[-1]
            for u in picks:yield 'map',u,'',None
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
        label = student.plain(node) or node.get('title') or node.get('aria-label','')
        if not label or label.lower() in ('ver noticia','leer más','más información'):
            # La llamada a la acción puede ser el único enlace de la tarjeta.
            # Nunca asociarla al titular de otra noticia del listado.
            card = node.parent
            for _ in range(3):
                if not card or card.name in ('main','body','html','[document]'):break
                if len(card.select('a[href]',limit=2))!=1:break
                headings = card.select('h1,h2,h3,h4',limit=2)
                if len(headings)==1:label = student.plain(headings[0])
                if headings or card.name=='article':break
                card = card.parent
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
        if kind in ('html','agenda','archive') and ('next' in node.get('rel',[]) or re.match(r'^(siguiente|següent|seguinte)\b',label,re.I)):
            yield 'archive',href,'',None
        if kind=='agenda' and re.fullmatch(r'eventos pasados|actividades anteriores|archivo de eventos',label,re.I):
            yield 'archive',href,'',None
        if not node.find_parent('footer') and (kind=='home' or not node.find_parent('nav')):
            yield 'article',href,label,None


PUBLISHED = ('[property="article:published_time"],[itemprop=datePublished],time.published,'
             'abbr.published:not(.dtstart),[title="Fecha de publicación"],.field--name-node-post-date,'
             '.field--name-created,.itemDateCreated,.data_article,.data:has(.dia):has(.any)')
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
    # La etiqueta genérica date por sí sola puede ser la de modificación.
    # Exigir además la entradilla de agencia «Municipio, fecha.» con el mismo día.
    for meta in soup.select('meta[name=date][content]'):
        try:day = datetime.strptime(meta['content'],'%d/%m/%Y').date()
        except ValueError:continue
        for node in soup.select('p'):
            text = student.plain(node)
            if not re.match(r'^[A-ZÁÉÍÓÚ][\w -]{2,36}, \d',text):continue
            match = next(ediciones.intervals(text),None)
            if match and match[1]==match[2]==day and text[match[0].end():].startswith('.'):
                dates[str(day)] = text[:match[0].end()]
    # Fecha visible de prensa y datación de agencia corroborada por un time.
    for node in soup.find_all(string=re.compile(r'^\s*Publicad[ao] el \d{1,2}\.\w{3}\.20\d\d\s*$',re.I)):
        if node.find_parent(['script','style','aside','footer','nav']):continue
        quote = node.strip()
        for _,a,_ in ediciones.intervals(quote.replace('.',' ')):dates[str(a)] = quote
    for node in soup.select('article p'):
        line = student.plain(node)
        if not re.match(r'^\([A-ZÁÉÍÓÚ][\w -]{2,36}, \d',line):continue
        stamp = next(ediciones.intervals(line),None)
        if stamp and line[stamp[0].end():].startswith(')'):
            day = str(stamp[1])
            if node.find_parent('article').select_one(f'time[datetime^="{day}"]'):
                dates[day] = line[:stamp[0].end()+1]
    return dates


def published(soup):
    dates = editorial(soup)
    if len(dates)==1:return next(iter(dates))


def same_event(source,name):
    """Nombre distintivo completo en el anuncio. Ni dominio ni tema acreditan identidad."""
    def words(title):
        return [estilos.norm(w) for w in re.findall(r'\w+',title)]
    if not name or not source or len(name)>165:return False
    source_words = words(source)
    parts = words(name)
    generic = {'taller','programacion','jornada','jornadas','hackathon','hackaton','ctf','universitario',
               'estudiantes','alumnos','para','curso','concurso','olimpiada','informatica','robotica',
               'edicion','universitaria','universidad','ciberseguridad','competicion','emprendimiento'}
    if not any(len(w)>=4 and not w.isdigit() and w not in generic for w in parts):return False
    if len(parts)==1 and not BRAND.search(name):return False
    years = set(re.findall(r'\b20\d\d\b',source))
    other = set(re.findall(r'\b20\d\d\b',name))
    if years and other and years!=other:return False
    key = ' '.join(w for w in parts if w not in other)
    article = ' '+' '.join(source_words)+' '
    return ' '+key+' ' in article


def targets(url,body,title):
    for node in body.select('a[href]',limit=400):
        if node.find_parent(['footer','nav','aside','form']):continue
        target = link(url,node['href'])
        if not target:continue
        if re.search(r'(?:^|\.)(?:forms?|docs|drive)\.',estilos.host(target)) or re.search(
                r'/(?:forms?|inscri\w*|registro|register|signup|responsepage)(?:[./?]|$)',target,re.I):continue
        label = student.plain(node)
        host = canales.normalized_host(target).split('.')[0]
        if (BRAND.search(host) or BRAND.search(label) or OFFICIAL.search(label)
                or topic(label) and same_event(title,label) and len(label)<len(title)
                or len(host)>=5 and estilos.norm(host) in estilos.norm(title) and domain(url)!=domain(target)):
            yield target


def headline(soup,label=''):
    main = soup.select_one('main,[role=main]') or soup
    event_titles = main.select('.event-title h3')
    if len(event_titles)==1 and main.select_one('h2') and student.plain(main.select_one('h2')).startswith('Información del evento'):
        return student.plain(event_titles[0])
    titles = [student.plain(h) for h in main.select('h1') if student.plain(h)]
    meta = soup.select_one('meta[property="og:title"]')
    og = ' '.join(meta.get('content','').split()) if meta else ''
    # En páginas propias el h1 del evento puede estar en la cabecera fuera de main.
    if not titles and soup.title:
        page_title = student.plain(soup.title)
        for node in soup.select('header h1'):
            name = student.plain(node)
            if topic(name) and page_title.startswith(name+' – '):return name
    if len(set(titles))>1 and soup.title:
        matches = [t for t in titles if topic(t) and estilos.norm(t)==estilos.norm(student.plain(soup.title))]
        if len(set(matches))==1:return matches[0]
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


def event_name(title):
    """Solo retirar la llamada a inscribirse si queda un nombre literal y completo."""
    start = re.match(r'(?i:(?:ya )?abiert[ao]s? (?:las inscripciones|el plazo de inscripción) '
                     r'(?:para |a )(?:la |el )?)',title)
    if start:
        name = title[start.end():]
        if (re.match(r'(?:[IVXL]+ |\d+[ªº] )?[A-ZÁÉÍÓÚ][\w-]+ ',name)
                and (re.match(r'(?:[IVXL]+|\d+[ªº]) ',name) or re.search(r' [A-ZÁÉÍÓÚ][\w-]{2,}',name))
                and topic(name) and not re.search(r'[,;!?]|\b(?:que|hasta|desde|este|próxim[oa]|\d+ de)\b',name,re.I)):
            return name
    return title


def content(soup,title):
    """Un único artículo atribuible al titular. No sumar fichas de un listado."""
    main = soup.select_one('main,[role=main]') or soup.body or soup
    # En Elementor, los article de una ficha pueden ser solo tarjetas relacionadas.
    single = main.select('[data-elementor-type="single-post"]')
    if len(single)==1 and any(student.plain(h)==title for h in single[0].select('h1')):
        for node in single[0].select('[data-elementor-type="loop"]'):node.decompose()
        return single[0]
    articles = [a for a in main.select('article') if not a.find_parent('article') and student.plain(a)]
    if not articles:return main
    if len(articles)==1:return articles[0]
    matches = [a for a in articles if any(student.plain(h)==title for h in a.select('h1,[itemprop=headline]'))]
    if len(matches)==1:return matches[0]


# Solo fechas gobernadas por una expresión de celebración. Una fecha suelta, incluso
# en un h1, una tarjeta, la fecha de modificación o una etiqueta time, no convoca.
CELEBRATES = re.compile(
    r'\b(?:se (?:celebra(?:rá|rà)?|desarrollará)|celebraremos|celebrará|tendrá lugar|tindrà lloc|'
    r'acogerá|acoge este |ven los días|fecha y hora(?:rio)?\s*:?|fecha de la fase (?:local|regional)\s*:|'
    r'fase (?:regional|local) en [^.;!?]{3,72}? el |fechas?(?: del? (?:evento|concurso|celebración|taller|encuentro))?\s*:|cuándo\s*:?|de este año\s*\(|'
    r'datos de interés 📅|taller (?=(?:lunes|martes|miércoles|jueves|viernes|sábado|domingo)\b)|'
    r'se convertirá,|gran final\s*:|(?:el|els) pr[oó]xim[oa]s?)'
    r'[^.;!?]{0,105}$',re.I)
WEEKDAYS = 'lunes martes miércoles jueves viernes sábado domingo'.split()
WEEKDAY = re.compile(r'\b('+'|'.join(WEEKDAYS)+r'),?\s*$',re.I)
SHORT_DATE = re.compile(r'(?<!\w)(?:'+evidencia.DAY+r'(?:'+evidencia.DE+evidencia.MONTH+r')?'
                        +evidencia.LINK+r')?'+evidencia.DM+r'(?!'+evidencia.YEAR_LINK+evidencia.YEAR+r')',re.I)


COURSE = re.compile(r'\bcurso(?: académico| escolar)? (20\d\d)\s*[/–-]\s*(20\d\d|\d\d)\b',re.I)


def short_dates(text,day,proof,spans):
    """El año nunca sale del reloj, la URL o el índice. La ventana editorial es de 120 días."""
    anchor = date.fromisoformat(day) if proof else None
    courses = {c.groups() for c in COURSE.finditer(text)}
    for m in SHORT_DATE.finditer(text):
        if any(a<=m.start()<b for a,b in spans):continue
        left,right = ediciones.context(text,m)
        sentence = left+m[0]+right
        if re.search(r'\b\d{1,2},\s*$',left) or re.search(r'\b\d{1,2} (?:y|al) el $',left,re.I):continue
        course = COURSE.search(sentence)
        if course and len(courses)!=1:continue
        if not anchor and not course:continue
        if re.search(r'\b(?:última del programa|otra sede)\b',left,re.I):continue
        first = int(course[1]) if course else anchor.year
        if course and course[2] not in (str(first+1),str(first+1)[-2:]):continue
        options = []
        for year in (first,first+1):
            try:a,b = evidencia.interval(m[0]+' de '+str(year))
            except ValueError:continue
            if course and not (date(first,9,1)<=a<=b<date(first+1,9,1)):continue
            if anchor and not 0<(a-anchor).days<=120:continue
            if any(y!=str(year) for y in re.findall(r'\b20\d\d\b',COURSE.sub('',sentence))):continue
            options.append((a,b))
        if len(options)==1:
            yield m,*options[0],course[0] if course else None


def schedule(text,day,proof):
    candidates = {}
    period = prosa.labelled_period(text)
    if period:
        # El siguiente turno descrito en prosa debe coincidir con la ficha local.
        for m in SHORT_DATE.finditer(text):
            left,_ = ediciones.context(text,m)
            weekday = WEEKDAY.search(left)
            if not weekday or not re.search(r'\b(?:el próximo )?tendrá lugar el \w+ $',left,re.I):continue
            try:start = evidencia.interval(m[0]+' de '+period.start[:4])[0]
            except ValueError:return
            if str(start)!=period.start or WEEKDAYS[start.weekday()]!=weekday[1].lower():return
        candidates[period.start,period.end] = period.citation,False,None
    spans = [m.span() for m in ediciones.INTERVAL.finditer(text)]
    explicit = [(m,a,b,None) for m,a,b in ediciones.intervals(text)]
    explicit.extend(short_dates(text,day,proof,spans))
    for m,a,b,course in explicit:
        left,right = ediciones.context(text,m)
        if re.search(r'\b(?:fase|final) nacional\b',left,re.I) and re.search(r'\b(?:fase local|sede occidental|fase regional|semifinales?)\b',text,re.I):continue
        if re.search(r'\b\d{1,2} (?:y|al) el $',left,re.I):continue
        # context() puede haber recortado «inscripción» al encontrar un segundo
        # rótulo. El sujeto de «se celebrará» no puede ser el plazo.
        preceding = text[max(0,m.start()-135):m.start()]
        if re.search(r'\b(?:plazo|inscripci[oó]n|registro|cierre) (?:de inscripci[oó]n )?'
                     r'(?:se celebrar[áà]|tendr[áa] lugar) [^.;!?]*$',preceding,re.I):continue
        cue = CELEBRATES.search(left)
        question = re.search(r'\b(?:Cuándo|Dónde (?:se realizará|desarrollaremos) (?:este |el )?taller)\?\s*'
                             r'(?:(?:lunes|martes|miércoles|jueves|viernes|sábado|domingo),? )?$',
                             text[max(0,m.start()-65):m.start()],re.I)
        if question:cue = question
        if not cue and re.match(r' a las \d{1,2}:\d\d\s*h? en (?:la|el) (?:Facultad|Escuela|Campus|Aula)\b',right,re.I):
            cue = re.search(r'\b(?:formación|taller|jornada) $',left,re.I)
        if not cue and m.span() in spans:
            # Ficha con día de la semana y hora, o bloque «Quan? … Qui?».
            if re.match(r'\s+\d{1,2}[:.]\d{2}\s*(?:horas?|[-–])',right,re.I):
                cue = WEEKDAY.search(left)
            elif re.match(r'\s+Qui\?',text[m.end():]) and re.search(r'\bQuan\?',text[max(0,m.start()-220):m.start()]):
                cue = re.search(r'\s*$',left)
        if (not cue and a<b and proof and m.span() not in spans and re.search(r'\bentre los días $',left,re.I)
                and not (ediciones.TENTATIVE.search(left) or ediciones.PAST.search(left))):
            # «Entre los días 13 y 14 ... celebra ... El evento comenzará ... del jueves 13».
            # El día de semana de la segunda mención debe acreditar el inicio de la primera.
            after = text[m.end():m.end()+650]
            confirm = re.match(r' [^.;!?]{1,56} celebra en [^.!?]{1,140}',after,re.I)
            repeat = re.search(r'\b(?:evento|encuentro) comenzará a las \d{1,2}:\d\d del '
                               r'(\w+) ('+evidencia.DM+r')\b',after,re.I)
            if confirm and repeat and repeat[1].lower()==WEEKDAYS[a.weekday()] and m[0].startswith(str(a.day)+' '):
                try:repeated_day = evidencia.interval(repeat[2]+' de '+str(a.year))[0]
                except ValueError:return
                if repeated_day==a:
                    candidates[str(a),str(b)] = (text[m.start()-len('Entre los días '):m.end()+repeat.end()],True,None)
            continue
        if not cue:continue
        if re.match(r'fechas?\s*:',cue[0],re.I) and not re.search(
                r'\b(?:horario|lugar|hora|sede|aula|inscripción|h\b|\d\d?:\d\d)',text[m.end():m.end()+90],re.I):continue
        if ediciones.EXCLUDE.search(cue[0]) or ediciones.PAST.search(left):continue
        if re.search(r'\b(?:publicad[ao]|actualizad[ao])\s+'+prosa.STAMP+r' ',left,re.I):
            left = cue[0]
        if re.search(r'\b(?:actualizad[ao]|publicad[ao]|modificad[ao]|fecha de publicación)\s*:?\s*$',left,re.I):continue
        if re.search(r'\b(?:hasta|cierre|límite|publicaci[oó]n|actualizaci[oó]n|plazo|registro|inscripci[oó]n|solicitudes|publicad[ao]|actualizad[ao])\b',left,re.I):continue
        if ediciones.TENTATIVE.search(left) or ediciones.TENTATIVE.match(right.strip()):return
        if re.search(r'\b(?:inscri\w*|solicitudes|entrega de propuestas)\b',right[:22],re.I) and not cue[0].lower().startswith('fecha'):continue
        if weekday:=WEEKDAY.search(left):
            if WEEKDAYS.index(weekday[1].lower())!=a.weekday():return
        inferred = m.span() not in spans
        if inferred and not (course or WEEKDAY.search(left) or re.search(
                r'se celebrar[áà]|tendr[áa] lugar|tindrà lloc|acogerá|el próximo',left,re.I)
                or re.search(r'\bse celebrar[áà] [^.;!?]*$',preceding,re.I)):continue
        when = cue[0]+m[0]
        if re.match(r'el próximo',cue[0],re.I) and not re.search(
                r'celebr|desarrollar|acogerá|tendrá lugar',left+' '+right,re.I):
            seat = re.match(r' el Campus de [^.;!?]{4,90} acogerá\b',text[m.end():],re.I)
            if not seat:continue
            when += seat[0]
        key = str(a),str(b)
        if key not in candidates or not inferred:candidates[key] = when,inferred,course
    # Horas o jornadas del programa dentro de un único intervalo completo.
    if len(candidates)>1:
        candidates = {(a,b):v for (a,b),v in candidates.items()
                      if all(a<=x<=y<=b for x,y in candidates)}
    if len(candidates)!=1:return
    (start,end),(quote,inferred,course) = next(iter(candidates.items()))
    if start<=max(str(descubrir.today()),day or ''):return
    fields = dict(start=(start,quote),end=(end,quote))
    if inferred and proof:fields['published'] = day,proof
    if course:fields['academicYear'] = course,course
    return start,end,fields


PARTICIPANTS = re.compile(
    r'\b(?:estudiantes, (?:docentes, )?profesionales y [^.;!?]{1,60} se darán cita|'
    r'(?:dirigid[oa]s? (?:fundamentalmente |principalmente )?al?|pensad[ao]s? para|'
    r'a quién(?: (?:va dirigido|se dirige))?|destinatarios?|participantes|buscamos|se invita a)\s*[:?]?\s*'
    r'(?:(?:toda|todo) )?(?:(?:la|el|los|las) )?(?:estudiantes|alumnado|alumnos|estudiantado|comunidad universitaria)|'
    r'(?:interés de los estudiantes de niveles preuniversitarios|'
    r'estudiantes (?:de [^.;!?]{1,48} |y jóvenes profesionales )?(?:trabajarán|se han inscrito en (?:esta|la) (?:cita|competición))|'
    r'diseñado para [^.;!?]{1,45} a estudiantes|puedes participar si estás cursando (?:ESO|bachillerato))|'
    r'estudiantes (?:de [^.;!?]{1,60} )?pondrán a prueba sus conocimientos|'
    r'(?:requisitos? |para participar: )estar estudiando (?:ESO|bachillerato|FP)\b|'
    r'Qui\? [^.;!?]{0,62}\. Universitaris i graduats recents|'
    r'(?:competición|prueba) [^.;!?]{1,42} que enfrenta a estudiantes)\b',re.I)


def participants(text):
    if match:=re.search(r'\b(?:concurso|competición), dirigid[ao] a centros educativos\b',text,re.I):
        if re.search(r'\b(?:j[uú]nior|secundaria|bachillerato)\b',text[max(0,match.start()-400):match.end()+90],re.I) and not re.search(
                r'\b(?:infantil|primaria|profesorado|docentes)\b',text[match.start():match.end()+90],re.I):
            return dict(eligibility=('audience',match[0]))
    for match in PARTICIPANTS.finditer(text):
        left = re.split(r'[.;!?]',text[max(0,match.start()-120):match.start()])[-1]
        # El siguiente campo puede contener créditos o nombrar también a egresados.
        left = re.split(r'\b(?:dirigido a|destinatarios|datos esenciales)\b',left,flags=re.I)[-1]
        if (not agg.INCIDENTAL.search(left+match[0])
                and not re.match(r' (?:de )?(?:infantil|primaria)\b',text[match.end():],re.I)):
            return dict(eligibility=('audience',match[0]))


def labelled_venue(text):
    """El municipio debe ir en el campo del lugar o en la sede de esa fase."""
    cities = {}
    pattern = (r'(?:\b(?:[Ll]ugar|[Dd]ónde)\s*[:?]? |\b[Ss]ede\s*: |'
               r'\ben (?:el |la )?(?=Facultad|Escuela|Campus|ETSI)|'
               r'\b[Pp]resencial en )[^.;!?]{0,88}?'
               r'(?:\(| · |, |\bCampus de |\bETSI\w* de )([A-ZÁÉÍÓÚÀ][\wÀ-ÿ-]*(?: [A-ZÁÉÍÓÚÀ][\wÀ-ÿ-]*){0,2})'
               r'(?=\)|[.,;!?]| Aula| Horario| Fecha| el \d|$)')
    direct = (r'\b(?:[Dd]ónde\??:? |[Ll]ugar:? |(?:fase (?:regional|local) )?en la ETSI\w* de |'
              r'(?:en el |: )Palacio de [^.,;!?]{3,48}? de )([A-ZÁÉÍÓÚÀ][\wÀ-ÿ-]+)'
              r'(?= el \d| [.,]|[.,;!?]|$| [¿]?[Aa] quién)')
    for m in (*re.finditer(pattern,text),*re.finditer(direct,text)):
        if city:=agg.geografia.CITY_KEYS.get(estilos.norm(m[1])):cities[city]=m[0]
    if cities:
        city = ediciones.unique(cities,'ambiguous_location')
        return city,dict(city=(city,cities[city]))


def phase_place(url,title,text,body,footer,scope):
    # La final nacional o la siguiente parada de la gira no ubican la cita local.
    if re.search(r'\bfase (?:local|regional)\b',text,re.I):
        text = re.sub(r'\b(?:gran )?(?:final|fase) nacional\b[^.;!?]*','',text,flags=re.I)
    if agg.CAMPUS_CITY.search(title):
        text = re.sub(r'\bTras la jornada celebrada\b[^.;!?]*','',text,flags=re.I)
    place = agg.news_place(url,title,text,body,footer,scope)
    if agg.ONLINE.search(text) or re.search(r'\b(?:online|en línea|virtual)\b',title,re.I):return place
    labelled = labelled_venue(text)
    if place and place[0] and labelled and labelled[0]!=place[0]:
        raise ediciones.Conflict('ambiguous_location')
    return labelled or place or local_venue(url,text,footer)


def local_venue(url,text,footers):
    """Prueba de sede sin trasladar el domicilio de la universidad al evento."""
    if agg.ONLINE.search(text) or re.search(r'\b(?:modalidad a distancia|se (?:celebrará|desarrollará) (?:online|en línea|en el extranjero))\b',text,re.I):return
    # Una universidad con nombre de ciudad acredita el país del centro, no su municipio.
    if domain(url) not in campuses() and not estilos.host(url).endswith(('.es','.gal','.cat')):return
    seat = re.search(r'\b(?:en (?:la )?(?:Escuela|Facultad|Campus) [^.;!?()]{2,90}? de la |'
                     r'celebra en la |en el Campus de [\w-]+ de la )'
                     r'Universi(?:dad|tat)(?: Polit[eèé]cnica)? de ([A-ZÁÉÍÓÚÀ][\wÀ-ÿ-]+)\b',text)
    if seat and agg.geografia.CITY_KEYS.get(estilos.norm(seat[1])):
        return None,dict(country=('ES',seat[0]),modality=('presencial',seat[0]))
    if acoge:=re.search(r'\b(?:La )?Universidad de ([A-ZÁÉÍÓÚ][\w-]+) acogerá\b',text):
        if agg.geografia.CITY_KEYS.get(estilos.norm(acoge[1])):
            return None,dict(country=('ES',acoge[0]),modality=('presencial',acoge[0]))
    if match:=re.search(r'\bedición de ([\w -]{3,48}?) se celebrará\b',text):
        if city:=agg.geografia.CITY_KEYS.get(estilos.norm(match[1])):
            return city,dict(city=(city,match[0]))
    if match:=re.search(r'\bC/ [^.;]{3,65}?, \d+\. ([A-ZÁÉÍÓÚ][\w-]+) (?=(?:lunes|martes|miércoles|jueves|viernes|sábado|domingo),)',text,re.I):
        if city:=agg.geografia.CITY_KEYS.get(estilos.norm(match[1])):
            return city,dict(city=(city,match[0]))
    venue = re.search(r'(?:Dónde:? (?:Escuela|Facultad)|Escuela de Ingenierías?) [^.;!?]{1,120}?'
                      r'Universidad de ([A-ZÁÉÍÓÚ][\w-]+)\b',text)
    if venue and (venue[0].startswith('Dónde') or text[venue.end():].startswith(' acogerá')):
        if agg.geografia.CITY_KEYS.get(estilos.norm(venue[1])):
            return None,dict(country=('ES',venue[0]),modality=('presencial',venue[0]))
    if domain(url) not in campuses():return
    # El acto nombra el campus y el artículo acredita a qué universidad pertenece.
    for m in re.finditer(r'\ben el (Campus de [\w-]+)\b',text):
        university = re.search(re.escape(m[1])+r' de la Universi(?:dad|tat)(?: Polit[eèé]cnica)? de ([\w-]+)',text)
        if university and agg.geografia.CITY_KEYS.get(estilos.norm(university[1])):
            return None,dict(country=('ES',university[0]),modality=('presencial',m[0]))
    # Un centro nombrado en una sesión presencial y el pie institucional español
    # prueban país. La dirección del rectorado no se traslada a la facultad.
    if match:=re.search(r'\btendrá lugar [^.;!?]{1,60}? en la (?:Facultad|Escuela) de [\w-]+\b',text):
        for footer in footers:
            if postal:=re.search(r'\b(\d{5}) ([\w-]+), España\b',footer):
                if (agg.geografia.CITY_KEYS.get(estilos.norm(postal[2])) and
                        re.search(r'Universidad de '+re.escape(postal[2])+r'\b',footer,re.I)):
                    return None,dict(country=('ES',postal[0]),modality=('presencial',match[0]))
    # La ciudad describe el propio acto y coincide con la dirección postal del centro.
    city_event = re.search(r'\b\w+ universitario de la ciudad de ([A-ZÁÉÍÓÚ][\w-]+)',text)
    if city_event and re.search(r'\ben el edificio de [^.;]{2,70}, donde se celebra el evento',text,re.I):
        city = agg.geografia.CITY_KEYS.get(estilos.norm(city_event[1]))
        if city and any(re.search(r'\b\d{5} '+re.escape(city)+r'\b',f) for f in footers):
            return city,dict(city=(city,city_event[0]))
    campus = re.search(r'Campus de ([^.;!?]{12,85}?) de la universidad acogerá',text)
    if campus:
        for footer in footers:
            match = re.search(r', ([A-ZÁÉÍÓÚ][\w-]+) \[Campus (?:internacional )?de '+re.escape(campus[1])+r'\]',footer,re.I)
            if match and (city:=agg.geografia.CITY_KEYS.get(estilos.norm(match[1]))):
                return city,dict(city=(city,match[0]),venue=(campus[0],campus[0]))
    # El edificio está identificado en la convocatoria y el pie de la escuela
    # acredita sedes españolas. No atribuir una de las direcciones ni municipio.
    hall = re.search(r'📍 Vestíbulo de la Escuela [^.;]{3,90}',text)
    if hall:
        for footer in footers:
            for m in re.finditer(r'\bSEDE [^.;]{0,100}?\b(\d{5}) ([\w-]+)',footer):
                if m[2] in agg.geografia._POSTAL.get(m[1],()):
                    return None,dict(country=('ES',m[0]),modality=('presencial',hall[0]))


def notice(doc,day,label='',organizations=None):
    """La noticia misma debe convocar. No tomar fecha, sede ni destinatarios del índice."""
    url,original,soup = doc
    title = headline(soup,label)
    body = content(soup,title)
    if not body or not title or len(title)>350:return
    dates = editorial(soup)
    if len(dates)>1:return
    day = next(iter(dates),None) or day
    if day and day>str(descubrir.today()):return
    proof = dates.get(day)
    footer = [student.plain(f) for f in soup.select('footer,[role=contentinfo],[class$="-footer"]')]
    for node in body.select(PUBLISHED+',time:not([itemprop]),[itemprop=dateModified],.updated,.related,.sidebar,aside,form,nav,footer,[role=contentinfo],[class$="-footer"]'):
        node.decompose()
    text = student.plain(body)
    if (not topic(title) and not (re.search(r'\binnovación\b',title,re.I) and BRAND.search(text[:1600]))
            and not (TECH.search(title) and agg.MEETING.search(text[:300]))
            and not (FORMATS.search(title) and INNOVATION.search(text[:1600]))
            and not (re.search(r'\bedición\b',title,re.I) and topic(text[:100]))):return
    if (agg.CANCELLED.search(text) or ediciones.withdrawn({},text) or NOISE.search(title)
            or agg.REPORT.search(title) or REPORT.search(title) or REPORT.search(text[:210])
            or re.search(r'\b(?:EFE|Europa Press|agencia de noticias)\b',original,re.I)):return
    if re.search(r'\b(?:multisede|multicampus|doble sede|varias sedes|h[ií]brid[oa]|dos sesiones|curso de pago|'
                 r'(?:precio|coste|tarifa|matrícula|inscripción)\b[^.]{0,20}[1-9]\d*\s*(?:€|euros))',text,re.I):return
    if agg.paid_course_risk(title,text):return
    if (event:=agg.structured(soup,url)[0]):
        # Las fichas de agenda sin cuerpo HTML deben acreditar los datos en Event.
        campus = not body.find('h1') and bool(event.get('url')) and not body.find('article')
        result = agg.extract(doc,campus=campus,organizations=organizations)
        if result and not result[2] and result[0]['start']>max(day or '',str(descubrir.today())):
            item,fields,_ = result
            item['occurrence'] = item['url']
            fields['occurrence'] = fields['url']
            return result
        return
    scope = agg.news_scope(body,text,organizations or {}) or participants(text)
    if not scope:return
    dates = schedule(text,day,proof)
    place = phase_place(url,title,text,body,footer,scope)
    # Punto de revisión de convocatorias incompletas, tras validar tema y público.
    name = event_name(title)
    if not dates or not place or not 4<=len(name)<=165:return
    start,end,fields = dates
    # Una etiqueta que contradice la fecha de celebración obliga a revisar.
    for attr,expected in (('startDate',start),('endDate',end)):
        for node in body.select(f'[itemprop="{attr}"]'):
            typed = descubrir.iso_day(node.get('datetime') or node.get('content'))
            if typed and typed!=expected:return
    city,location = place
    title = name
    category = panorama.category(title)
    name_quote = title
    if title not in original:
        meta = soup.select_one('meta[property="og:title"]')
        if not meta or title not in meta.get('content',''):return
        name_quote = ediciones.Markup(str(meta),'og:title')
    citation = name_quote
    if re.search(r'\bolimp[ií]ada\b',title,re.I):category = 'Competiciones'
    elif BRAND.search(title) and not panorama.CTF.search(title):category = 'Hackathons'
    if category=='Conferencias':
        for kind,pattern in (('Talleres',r'taller|programa formativo|clase abierta'),
                             ('Hackathons',r'hackath?[oó]n'),('Competiciones',r'competición')):
            if match:=re.search(r'\b(?:'+pattern+r')\b',text[:1500],re.I):
                category,citation = kind,match[0]
                break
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
        title=CASE WHEN news_pages.kind='home' AND excluded.kind='home' AND (excluded.depth=0 OR (news_pages.depth>0 AND coalesce(news_pages.title,'')=''))
                   THEN excluded.title ELSE news_pages.title END,
        published=coalesce(news_pages.published,excluded.published)""",
        (canales.canonical(url),url,kind,parent,depth,title[:240],day,student.now(),student.now()))


def candidate(kind,href,label):
    """El índice no siempre menciona la disciplina. Confirmarla en el detalle."""
    if not label or len(label)>350:return False
    if topic(label):return True
    if NOISE.search(label) or REPORT.search(label) or agg.REPORT.search(label):return False
    if re.search(r'/eventos?/',href or '') and TECH.search(label):return True
    if re.search(r'\btaller\b',label,re.I):
        return bool(kind=='agenda' or re.search(r'/actividades/',href or '')
                    or re.search(r'\bpara (?:los )?estudiantes\b',label,re.I))
    return bool(re.search(r'\b(?:regresa|vuelve|nueva edici[oó]n)\b.{0,32}\bcampus\b.{0,60}\binnovaci[oó]n\b',label,re.I))


def index(c,row,url,raw,maps):
    kind = row['kind']
    if kind=='home':
        role = row['title'] if 'title' in row.keys() else ''
        if role not in ('directory','structure'):
            for k,target in channels(url,raw,maps).items():
                enqueue(c,target,k,url)
            # En algunas escuelas coexisten prensa y un tablón del alumnado.
            for a in raw.select('a[href]'):
                if not re.fullmatch(r'avis[oa]s|tauler d.anuncis|tablón de (?:avisos|anuncios)|avisos e novidades',
                                    student.plain(a),re.I):continue
                target = link(url,a['href'])
                if target and related(url,target):
                    enqueue(c,target,'html',url)
                    break
        if row['depth']<4:
            legacy = 0
            for child,target in dict.fromkeys(branches(url,raw,role)):
                if child=='centre':
                    legacy += 1
                    if legacy>5:continue
                enqueue(c,target,'home',url,row['depth']+1,child)
        if role in ('directory','structure'):return 'index'
    count = 0
    for child,href,label,day in entries(kind,url,raw):
        if child=='article' and not candidate(kind,href,label):continue
        if not (target:=link(url,href)) or not related(url,target):continue
        if child=='archive':
            # Solo el enlace siguiente del paginador de la misma sección. Sin fabricar páginas.
            if row['depth']>=8:continue
            if kind=='archive' and (urlsplit(url).path!=urlsplit(target).path
                    or not re.search(r'[?&](?:page|p|start|pagina)=\d+',target)):continue
        elif child!='article' and row['depth']>=2:continue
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
        # Una lectura diferida, sin petición anidada. Comparte el cupo de series.
        sites = list(dict.fromkeys(targets(url,body,title)))
        sites.sort(key=lambda u:not (BRAND.search(estilos.host(u)) or
                                     canales.normalized_host(u).split('.')[0] in estilos.norm(title)))
        sites = sites[:1]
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
    linked = row['parent'] and not row['depth']
    if linked and not same_event(row['title'],title):return 'discarded'
    if row['depth'] and canales.title_key(row['title'])!=canales.title_key(name):return 'discarded'
    src = dict(name=name)
    if not ediciones.official(src,doc,row['url']):return 'discarded'
    if not linked and row['depth']<2 and not agg.CANCELLED.search(text) and (found:=ediciones.edition_link(src,doc)):
        if target:=link(url,found[0]):enqueue(c,target,'series',url,row['depth']+1,name)
    if (REPORT.search(title+' '+student.plain(soup)[:360]) or agg.REPORT.search(title)
            or re.search(r'\b(?:EFE|Europa Press|agencia de noticias)\b',text,re.I)):return 'waiting'
    result = agg.extract(doc)
    if linked:
        if not result or result[2]:result = notice(doc,day)
        if result:
            item = result[0]
            if not same_event(row['title'],item['name']):return 'discarded'
            years = set(re.findall(r'\b20\d\d\b',row['title']))
            if years and years!={item['start'][:4]}:return 'discarded'
            if canales.canonical(url)!=canales.canonical(item['url']):return 'discarded'
    return save(c,doc,result,blocked)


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
    # Límite independiente del tamaño del archivo. Las revisiones activas conservan turno.
    follow = QUOTAS['series']
    due.sort(key=lambda r:not (r['result'] in ('verified','doubt') or
                                r['kind']=='article' and r['parent'] and not r['last_read']))
    for row in turnos.alternate(due,turnos.campus):
        k = row['kind'] if row['kind'] in budget else 'index'
        host = domain(row['url'])
        cap = turnos.quota(domains[host],turnos.window('noticias'),PER_DOMAIN)+urgent[host]
        if not budget[k] or counts[host]>=cap:continue
        if k=='series' and row['parent'] and row['result'] not in ('verified','doubt'):
            if not follow:continue
            follow -= 1
        counts[host] += 1
        budget[k] -= 1
        yield row


def read(row):
    raw,url = estilos.fetch(row['url'],binary=True,allow=allowed)
    if not related(row['url'],url):raise ValueError('Traslado sin verificar')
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
        role = root.get('kind','')
        enqueue(c,root['url'],'home',title=role if role in ('school','directory') else '')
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
