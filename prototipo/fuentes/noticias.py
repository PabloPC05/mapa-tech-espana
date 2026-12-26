"""Prensa universitaria. Un índice solo propone URL, nunca datos de una ficha."""
from collections import Counter
from dataclasses import dataclass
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

from bs4 import BeautifulSoup, NavigableString
from defusedxml import ElementTree

import agregadores as agg
import canales
import cobertura
import descubrir
import ediciones
import estilos
import fechas_noticias as fechas
from fechas_noticias import CELEBRATES
import operacion
import panorama
import student
import turnos

# Mínimos para absorber ráfagas pequeñas. El censo fija el cupo en régimen.
QUOTAS = {'home': 8, 'index': 24, 'article': 32, 'series': 8}
PER_DOMAIN = 3
SLOW = 90  # Segundos por ciclo en una web que pide pausas largas en robots.txt.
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
STUDENT_SECTION = re.compile(
    r'(?:asociacionismo|associacionisme|asociaciones|associacions|asociacións|'
    r'(?:delegaci[oó]n?(?: general)?|consejo|consell|consello)(?= ))'
    r"(?: (?:de |do |d[’']|del |da )?(?:estudia\w*|estuda\w*|alum\w*))?",re.I)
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


# Raíces por materia y formato. Una mención en el pie o en la biografía de
# un ponente no basta para decidir qué actividad anuncia el titular.
SUBJECT = re.compile(
    r'\b(?:empr[eè]n\w*|entrepreneur\w*|ekintzail\w*|start[ -]?ups?|'
    r'prototip\w*|design thinking|ideas? de negocio|model\w* de negoci\w*|incuba\w*|pitch|business plan|'
    r'ciber\w*|cyber\w*|ziber\w*|seguridade inform\w*|software|comput\w*|inform[áàa]ti\w*|'
    r'programa[cz]\w*|coding|code|algorit\w*|teleco\w*|rob[oóò]t\w*|video[ -]?(?:jueg|xog|joc|game)\w*|'
    r'ingenier\w*|enxe[ñn]ar\w*|enginy\w*|ingeniar\w*|engineering|tecnol\w*|teknolog\w*|'
    r'intel\w*(?:[·.]\w*)? artificial|adimen artifizial\w*|machine learning|big data|data science|'
    r'ia|ai|llms?|gpt\w*|python|raspberry|arduino|linux|blockchain|cloud|open source|'
    r'drones?|automatiza\w*|electr[oòó]nic\w*|microcontrol\w*|hardware|dades|'
    r'ciencia de datos|datos abiertos|data analytics|anal[ií]tica de datos|fabricaci[oó]n aditiva|iot|'
    r'\w*qu[áaà]nti\w*|digi[tz]\w*|tic|stem|steam|3d)\b',re.I)
CONTEST = re.compile(
    r'\b(?:\w*hack\w*|(?!marath)\w{3,}ath[oó]n|datat[oó]n|ctfs?|capture the flag|game ?jam|\w+jam|'
    r'cyberchallenge|install party|ideat[oó])\b',re.I)
PRACTICAL = re.compile(
    r'\b(?:taller\w*|obradoiro\w*|workshop\w*|tailer\w*|concurs\w*|certame\w*|lehiaket\w*|contest\w*|'
    r'competi\w*|olimp[ií]ad\w*|desaf[ií]\w*|retos?|reptes?|erronk\w*|challenges?)\b',re.I)
MEETING = re.compile(
    r'\b(?:[jx]ornad\w*|encuentr\w*|encontro\w*|trobada\w*|topaket\w*|meeting\w*|'
    r'charla\w*|xerrad\w*|faladoir\w*|hitzald\w*|talks?|confer[eè]nci\w*|meetup\w*|'
    r'feria\w*|feira\w*|fira\w*|fair\w*|mostra\w*|azok\w*|foro\w*|f[oò]rum\w*|'
    r'semana|setmana|astea|demo day|ekitaldi\w*|evento\w*|programme?|programa|bootcamp|'
    r'clase abierta|masterclass|caf[eé]|ciclo|sesio\w*|sesi[oó]n|sessi[oó]|'
    r'networking|summit|festival|presentaci[oó]n?)\b',re.I)
ASSOCIATIONS = re.compile(
    r'\b(?:asociacionismo|associacionisme|asocia[cz]i[oó]n\w* (?:estud\w*|de estud\w*)|'
    r'associacions? (?:d[’\']estudiants?|estudiantils?)|representación estudiantil|'
    r'conse(?:jo|llo) de estudiant\w*|student societies|ikasle elkarte\w*)\b',re.I)
OFF_TOPIC = re.compile(
    r'\b(?:congres\w*|congr[eéè]s\w*|kongres\w*|symposi\w*|simposi\w*|tesi\w*|thesis|doctoral\w*|'
    r'grado en|grau en|degree in|plan de estudios|asignatura|curso reglado|matriculaci\w*|'
    r'conciert\w*|concert\w*|teatr\w*|deport\w*|esportiu\w*|kirol\w*|sports?|cultural\w*|'
    r'exposici[oó]\w*|exhibici[oó]n|cinema|literatur\w*|f[uú]tbol|musical\w*)\b',re.I)
PAST = re.compile(r'\b(?:victoria|celebraron|reunió|contó con|asistieron|participaron|finalizó|'
                  r'concluyó|clausuró|acolleu|celebrou\w*|va acollir|va reunir|took place|'
                  r'was held|hosted|ospatu zen|egin zen|bildu ziren)\b',re.I)


@dataclass(frozen=True)
class Signals:
    subject: int
    activity: int
    practice: bool
    penalty: int

    @property
    def score(self):
        return min(self.subject,self.activity)-self.penalty


def classify(title,text=''):
    lead = text.removeprefix(title).strip()
    parts = ((title,6),(lead[:420],4),(lead[420:1450],3),(lead[1450:3200],1))
    subject = activity = 0
    practice = False
    for part,weight in parts:
        contest = CONTEST.search(part)
        hands_on = contest or PRACTICAL.search(part)
        if contest or SUBJECT.search(part) or ASSOCIATIONS.search(part):subject = max(subject,weight)
        if hands_on or MEETING.search(part):activity = max(activity,weight)
        if hands_on and weight>=4 and (weight==6 or not MEETING.search(title)):practice = True
    penalty = 8 if OFF_TOPIC.search(title) or PAST.search(title) else 0
    if OFF_TOPIC.search(lead[:420]) and not (CONTEST.search(title) or ASSOCIATIONS.search(lead[:1450])):penalty += 2
    if re.search(r'\b(?:congres\w*|symposi\w*|tesis|doctoral)\b',lead[:500],re.I):penalty += 6
    if PAST.search(lead[:320]):penalty += 5
    return Signals(subject,activity,practice,penalty)


def topic(label):
    if NOISE.search(label) or REPORT.search(label) or agg.REPORT.search(label):return False
    return classify(label).score>=3 or agg.relevant(label) or agg.campus_topic(label)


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
        if re.search(r'/(?:20\d\d|grados|titulaciones|fps|departamento-[^/]+|masters?|masteres|doctorado|masters-y-postgrados)(?:/|$)',url,re.I):continue
        if STUDENT_SECTION.fullmatch(label) and domain(base) in campuses():
            # No abrir directorios de asociaciones estáticos ni otra copia de la portada.
            if (estilos.host(base)!=estilos.host(url) or
                    re.search(r'/(?:actividades|agenda|noticias|eventos|actualidad|noticies|activitats)/',url)):
                yield 'students',url
            continue
        if re.search(r'/noticias?(?:/|$)',url,re.I):continue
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
OFFICIAL = re.compile(r'(?:web (?:oficial|del (?:evento|concurso))|página oficial|'
                      r'más información|més informació|bases (?:legales|del concurso))',re.I)


def beside_title(root):
    """Fecha completa y ya pasada que ocupa sola su texto junto al titular.

    Muchos portales no etiquetan la publicación. Una fecha futura en ese lugar es
    la del acto, y dos distintas no permiten saber cuál es la editorial."""
    heading = root.find('h1') or root.find('h2')
    if not heading:return
    # En una ficha de agenda la fecha contigua al titular es la del acto.
    page = root.find_parent('html') or root
    own = page.select_one('link[rel~=canonical][href],meta[property="og:url"][content]')
    trail = ' '.join(student.plain(n) for n in page.select('[class*=breadcrumb],[class*=pathway]')[:3])
    if re.search(r'/(?:[\w-]*event[\w-]*|agenda|actividad(?:es)?|axenda|calendar\w*)(?:/|$)',
                 (own.get('href') or own.get('content')) if own else '',re.I) or re.search(
                 r'\b(?:eventos?|agenda|actividades|axenda|calendario|esdeveniments)\b',trail,re.I):return
    near = [*heading.find_all_next(string=True,limit=40),*heading.find_all_previous(string=True,limit=25)]
    found = {}
    for node in near:
        if type(node) is not NavigableString or not 8<=len(node.strip())<=45:continue
        if node.find_parent(['script','style','nav','aside','footer','a','title','form','li','table']):continue
        owners = (node.parent,node.parent.parent)
        if any(re.search(r'updat|modif|actualiz|event|start|end-date',' '.join(o.get('class',[]))+str(o.get('itemprop','')),re.I)
               for o in owners if o):continue
        quote = ' '.join(node.split())
        line = re.sub(r'^(?:'+'|'.join(fechas.DAYS)+r')\s*,?\s+|[\s,|·-]+(?:a las )?\d{1,2}[:.]\d\d(?: ?h)?$','',quote,flags=re.I)
        match = fechas.EXPRESSION.fullmatch(line)
        if not match or match['short'] or match['pair']:continue
        # Un rótulo previo indica que es un campo del acto.
        label = node.find_previous(string=lambda s:type(s) is NavigableString and s.strip())
        if label and re.search(r'(?:actualizad[ao]|actualización|modificación|fecha|cuándo|inicio|fin|data|hasta|plazo|día)\s*:?\s*$',label.strip(),re.I):continue
        try:resolved = fechas.resolve(match,None,line)
        except ValueError:continue
        if resolved and resolved[0]==resolved[1]<=descubrir.today():found[str(resolved[0])] = quote
    if len(found)==1:return next(iter(found.items()))


def editorial(soup):
    """Metadatos de publicación, seguidos de dataciones visibles del propio detalle."""
    dates = {}
    for node in soup.select(PUBLISHED+',meta[name="pubdate"],meta[name="datePublished"]'):
        if node.get('itemprop')=='dateModified' or node.find_parent(['aside','nav','footer']):continue
        if node.name=='time' and re.search(r'\b(?:días?|meses|hours?|ago)\b',student.plain(node),re.I):continue
        value = node.get('content') or node.get('datetime') or student.plain(node)
        iso = descubrir.iso_day(value[:10])
        if not iso:iso = next((str(a) for _,a,b in ediciones.intervals(value) if a==b),None)
        if not iso and (short:=re.fullmatch(r'(\d{1,2}) (gen|febr|set|des)\.?,? (20\d\d)',value,re.I)):
            month = {'gen':1,'febr':2,'set':9,'des':12}[short[2].lower()]
            iso = descubrir.iso_day(f'{short[3]}-{month:02}-{int(short[1]):02}')
        if iso:dates[iso] = ediciones.Markup(str(node),'fecha de publicación')
    for node in soup.select('script[type="application/ld+json"]'):
        raw = str(node.string or '')
        if 'datePublished' not in raw:continue
        try:data = json.loads(raw)
        except (ValueError,RecursionError):continue
        rows = data if isinstance(data,list) else [data]
        if isinstance(data,dict) and isinstance(data.get('@graph'),list):rows += data['@graph']
        for row in rows:
            if not isinstance(row,dict) or row.get('@type') not in ('Article','NewsArticle','BlogPosting'):continue
            if isinstance(row.get('datePublished'),str) and (iso:=descubrir.iso_day(row['datePublished'])):
                dates[iso] = ediciones.Markup(raw,'fecha de publicación: datePublished')
    if dates:return dates

    # Fecha genérica solo si coincide con la datación de agencia en la entradilla.
    generic = soup.select_one('meta[name=date][content]')
    if generic:
        for node in soup.find_all('p'):
            line = student.plain(node)
            if not re.match(r'^[A-ZÁÉÍÓÚ][\w -]{2,36}, \d',line):continue
            stamp = next(ediciones.intervals(line),None)
            if stamp and stamp[1]==stamp[2] and line[stamp[0].end():].startswith('.'):
                if generic['content']==stamp[1].strftime('%d/%m/%Y'):
                    dates[str(stamp[1])] = line[:stamp[0].end()]
    root = soup.select_one('main,[role=main]') or soup.body or soup
    # Dataciones de prensa. Evitar confundir una etiqueta time de agenda con la publicación.
    for node in root.find_all(string=re.compile(r'20\d\d'),limit=55):
        if len(node)>130 or node.find_parent(['script','style','nav','aside','footer','a','title']):continue
        quote = ' '.join(node.split())
        line = re.sub(r'(?<=\d)\.(?=\w{3}\.)|(?<=\w)\.(?=20\d\d)',' ',quote)
        match = next(ediciones.intervals(line),None)
        if not match or match[1]!=match[2]:continue
        left,right = line[:match[0].start()],line[match[0].end():]
        tag = node.parent
        context = ' '.join(tag.get('class',[])+tag.parent.get('class',[])) if tag.parent else ''
        if tag.get('itemprop') or re.search(r'updat|modif|event|start|end-date',context,re.I):continue
        explicit = re.fullmatch(r'(?:publicad[ao]|publicat|published|posted)(?: el| on)?\s*:?\s*',left,re.I)
        dateline = re.fullmatch(r'\(?[A-ZÁÉÍÓÚ][\w -]{2,36}\. \w+, ',left)
        press = re.search(r'\b(?:post|entry|article|metadata|news|publica)\w*\b',context,re.I)
        if not left and tag.name=='li' and 'date' in context and re.search(r'share|compart',str(tag.parent)[:450],re.I):
            press = True
        if tag.name=='time' and not left and tag.find_previous(['h1','h2']):
            following = node.find_next(string=lambda value:type(value) is NavigableString and value.strip())
            if following and re.match(r'\s*(?:tweet|compartir|share|facebook)\b',following,re.I):press = True
        if right.strip(' .)') or not (explicit or dateline or not left and press):continue
        if press and dates:continue
        dates[str(match[1])] = quote
    if not dates:
        for node in root.select('time[datetime]'):
            day = descubrir.iso_day(node.get('datetime'))
            if not day:continue
            for line in root.find_all('p',limit=12):
                value = student.plain(line)
                if not re.match(r'^\([A-ZÁÉÍÓÚ][\w -]{2,36}, \d',value):continue
                match = next(ediciones.intervals(value),None)
                if match and str(match[1])==day and value[match[0].end():].startswith(')'):
                    dates[day] = value[:match[0].end()+1]
    if not dates and (found:=beside_title(root)):dates[found[0]] = found[1]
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
    """Cruzar la jerarquía visible con metadatos y enlace, incluso fuera de main."""
    meta = soup.select_one('meta[property="og:title"][content]')
    og = ' '.join(meta['content'].split()) if meta else ''
    page = student.plain(soup.title) if soup.title else ''
    references = [estilos.norm(t) for t in (og,page,label) if t]
    scores = {}
    for h in soup.select('h1,h2,h3,[itemprop=headline]',limit=90):
        if h.find_parent(['aside','nav','footer','form']) or h.name!='h1' and h.find_parent('a'):continue
        if 'visually-hidden' in h.get('class',[]) and h.name=='h1' and student.plain(h)==page:continue
        name = student.plain(h)
        key = estilos.norm(name)
        if len(key)<4 or len(name)>350:continue
        score = 6 if h.name=='h1' else 2 if h.name=='h2' else 1
        score += 3*bool(h.find_parent('article') or h.get('itemprop')=='headline')
        score += 2*bool(h.find_parent('main'))
        score += 7*any(ref.startswith(key) for ref in references)
        score += 4*bool(h.name=='h1' and topic(name))
        score += 4*bool(CONTEST.search(name) or PRACTICAL.search(name) or MEETING.search(name))
        score += 2*bool(SUBJECT.search(name))
        if h.find('a',href=True):score -= 5
        if re.fullmatch(r'noticias?|actualidad|eventos?|convocatoria|agenda|news|inicio|información del evento',name,re.I):
            score -= 10
        scores[name] = max(score,scores.get(name,-20))
    for raw,weight in ((og,8),(page,5)):
        if not raw:continue
        name = re.split(r' [|–-] ',raw)[0]
        if name not in scores:scores[name] = weight+4*bool(topic(name))
    return max(scores,key=scores.get,default='')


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
    """Una noticia o una ficha, nunca la unión de las tarjetas de una portada."""
    main = soup.select_one('main,[role=main]') or soup.body or soup
    articles = [a for a in main.find_all('article') if not a.find_parent('article') and student.plain(a)]
    if not articles:
        # Portales sin <article> ni <main>. Elegir el ancestro del titular con
        # párrafos propios y poca navegación, conservando las tablas de la ficha.
        if main.name not in ('body','[document]'):return main
        headings = [h for h in main.select('h1,h2,[itemprop=headline]') if student.plain(h)==title]
        if len(headings)==1:
            for block in headings[0].parents:
                if block is main:break
                if block.name not in ('div','section'):continue
                paragraphs = block.find_all(['p','td'],limit=15)
                if sum(len(student.plain(p)) for p in paragraphs if not p.find('a'))<330:continue
                if len(block.find_all('a',limit=30))<30:return block
        return main
    own = [a for a in articles if any(student.plain(h)==title for h in a.select('h1,h2,h3,[itemprop=headline]'))]
    if len(own)==1:return own[0]
    # Si el titular y la prosa están fuera de las tarjetas, éstas son relacionadas.
    external = any(student.plain(h)==title and not h.find_parent('article') for h in main.select('h1,h2,h3'))
    if external and any(len(student.plain(p))>=85 and not p.find_parent(['article','a']) for p in main.find_all('p')):
        for a in articles:a.decompose()
        return main
    if len(articles)==1:return articles[0]


def schedule(text,day,proof):
    return fechas.choose(text,day,proof)[0]


STUDENTS = re.compile(
    r'\b(?:estudiant\w*|estudant\w*|alumn(?:[oa]s?|at|ado)|universitari(?:os|as|s)|student\w*|ikasle\w*|'
    r'comuni[dt]a[dt]e? universita\w*|centros educativos de (?:educación secundaria|bachillerato))\b',re.I)
INVITATION = re.compile(
    r'\b(?:dirigi\w*|destin\w*|adreç\w*|pensa[dt]\w*|ober[tx]\w*|abiert\w*|abert\w*|deseñ\w*|diseñ\w*|'
    r'invit\w*|convo[ck]\w*|buscamos|participa\w*|reunir\w*|reunimos|reúne|asistir\w*|'
    r'a quién|si eres|se darán cita|enfrentar\w*|trabajarán|pondrán|podr\w*|inscri\w*|'
    r'ide(?:en|arán)|prototip\w*|diseñarán|presentarán|apuntarse|inscriure\w*|'
    r'aurkeztu\w*|zuzend\w*|attend\w*|invited|for|aimed|open to)\b',re.I)
RESTRICTED = re.compile(
    r'\b(?:para|dirigid\w* a|adreçat a|destinatari\w*:?|a quién[^?]{0,20}\?|exclusiv\w*|solo|for|per a|só)\s+'
    r'(?:(?:el|los|la|las|o|os|els|tots|el personal|personal)\s+){0,3}'
    r'(?:docent\w*|profes\w*|profess\w*|maestr\w*|investigador\w*|PDI|PAS|PTGAS|personal|'
    r'primaria|infantil|niñ\w*|mayores|alumni|egresad\w*|empresas?|directiv\w*|teachers?|staff|researchers?)\b|'
    r'\b(?:no (?:es |está )?dirigid\w*|profesionales únicamente|staff only|descuento para|discount for)\b',re.I)


def participants(text):
    """Destinatario y acción deben estar próximos y dentro de la misma frase."""
    if m:=re.search(r'\b(?:requisitos?|para participar)\s*:? estar (?:estudiando|cursando) (?:ESO|bachillerato|FP)\b',text,re.I):
        return dict(eligibility=('audience',m[0]))
    for match in STUDENTS.finditer(text):
        left = re.split(r'[.;!\n]',text[max(0,match.start()-120):match.start()])[-1]
        right = re.split(r'[.;!?\n]',text[match.end():match.end()+140])[0]
        quote = (left+match[0]+right).strip()
        # La respuesta a una pregunta de público puede ocupar varias frases.
        question = re.search(r'\b(?:qui|a quién|who|para quen|norentzat)\s*\?[^!?\n]{0,80}$',
                             text[max(0,match.start()-100):match.start()],re.I)
        if question and not agg.INCIDENTAL.search(question[0]+quote):
            return dict(eligibility=('audience',question[0]+match[0]))
        action = re.search(r'\b(?:dirigid\w*|destin\w*|adreç\w*|pensad\w*|invit\w*|convoc\w*)\s*(?:a|al|para)\s*:?\s*(?:(?:todos|los|el|las|tots|els|les) )*$',left,re.I)
        if action and not agg.INCIDENTAL.search(left[-65:]) and not re.match(r' (?:de )?(?:infantil|primaria|anterior)',right,re.I):
            return dict(eligibility=('audience',action[0]+match[0]))
        if agg.INCIDENTAL.search(quote) or PAST.search(quote):continue
        if INVITATION.search(quote):return dict(eligibility=('audience',quote))


def audience(url,title,text,body,organizations,signals):
    if organizations is None:organizations = {}
    scope = agg.news_scope(body,text,organizations,title) or participants(text)
    if scope:return scope
    if not signals.practice or not cobertura.institution(None,url):return
    if agg.RESERVED.search(text) or agg.ADMISSION.search(title) or RESTRICTED.search(text):return
    return dict(eligibility=('audience',ediciones.Markup(url,'convocatoria participativa de la universidad')))


def labelled_venue(text):
    """El municipio debe ir en el campo del lugar o en la sede de esa fase."""
    cities = {}
    for m in re.finditer(r'\b(?:en el|en un|al) [Cc]ampus de ([A-ZÁÉÍÓÚÀ][\wÀ-ÿ-]+)(?=[.,;]|$)',text):
        if city:=agg.geografia.CITY_KEYS.get(estilos.norm(m[1])):cities[city] = m[0]
    for m in re.finditer(r'\b(?:Lugar|Lloc|Dirección|Adreça)\s*:? [^;!?]{1,125}?\b(\d{5}) +([A-ZÀ-Ý][\w-]+)(?=[,.]|$)',text):
        city = agg.geografia.CITY_KEYS.get(estilos.norm(m[2]))
        if city and (possible:=agg.geografia._POSTAL.get(m[1])):
            if city not in possible:return
            cities[city] = m[0]
    pattern = (r'(?:\b(?:[Ll]ugar|[Dd]ónde|On)\s*[:?]? |\b[Ss]ede\s*: |'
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
        text = re.sub(r'\b(?:tras|después de) [^.;!?]{0,40}\b(?:celebrad\w*|anterior)\b[^.;!?]*','',text,flags=re.I)
    place = agg.news_place(url,title,text,body,footer,scope)
    if agg.ONLINE.search(text) or re.search(r'\b(?:online|en línea|virtual)\b',title,re.I):return place
    labelled = labelled_venue(text)
    if place and place[0] and labelled and labelled[0]!=place[0]:
        raise ediciones.Conflict('ambiguous_location')
    return labelled or place or local_venue(url,text,footer,organizer='organizationId' in scope)


def local_venue(url,text,footers,*,organizer=False):
    """El censo y la sede acreditan país. Nunca trasladar la dirección del rectorado."""
    if agg.ONLINE.search(text) or re.search(r'\b(?:extranjero|en el exterior|abroad|'
                                           r'(?:celebrará|desarrollará|modalidad) (?:online|virtual|en línea|a distancia))\b',text,re.I):return
    known = cobertura.institution(None,url)
    if not known and not estilos.host(url).endswith(('.es','.gal','.cat')):return
    # Edificio, institución y acto en la misma cláusula.
    campus = re.compile(r'\b(?:campus|faculta\w*|fakultate\w*|universi(?:dad|tat|dade)|escuela|escola|eskola|'
                        r'centro|centre|instituto|edifici\w*|biblioteca|auditori\w*|sal[oó]n|'
                        r'sala|aula|aretoa|laboratori\w*|espacio de|parque|parc|fundaci[oó]n|ETSI\w*|EPS\w*)\b',re.I)
    relation = re.compile(r'\b(?:en|na|no|a la|at|lloc|lugar|dónde|kokapena|sede|presencial|'
                          r'acog\w*|acoll\w*|albergar\w*|organiza\w*|organitz\w*|convoca\w*|invita\w*)\b|📍',re.I)
    if m:=re.search(r'\bedición de ([\w -]{3,48}?) se celebrará\b',text,re.I):
        if city:=agg.geografia.CITY_KEYS.get(estilos.norm(m[1])):
            return city,dict(city=(city,m[0]))
    sites = []
    for m in campus.finditer(text):
        left = re.split(r'[;.!?\n]',text[max(0,m.start()-110):m.start()])[-1]
        right = re.split(r'[;.!?\n]',text[m.end():m.end()+120])[0]
        quote = (left+m[0]+right).strip()
        quote = re.split(r'\b(?:con la colaboración|con el patrocinio|colaboran\s*:|organiza\s*:)',quote,flags=re.I)[0].strip()
        if m[0] not in quote or not relation.search(quote):continue
        if re.search(r'\b(?:no se|información de|patrocin\w*|colabora\w*|curso online)\b',quote,re.I):continue
        # La indicación de lugar y el sujeto de «acogerá» tienen prioridad sobre
        # referencias al convocante. Un edificio genérico requiere uso locativo.
        score = 3 if re.search(r'\b(?:lugar|lloc|dónde|kokapena|acog\w*|acoll\w*|albergar\w*)\b|📍',quote,re.I) else 0
        if re.search(r"\b(?:en|na|no|a|at|in) (?:la |el |l[’']|the )?$",left,re.I):score += 3
        if organizer and not score:continue
        if not score and not re.search(r'\b(?:convoca\w*|invita\w*|organiza\w*|organitz\w*|presencial)\b',quote,re.I):continue
        institution = re.search(r'\bUniversi(?:dad|tat|dade)(?: Polit[eèé]cnica)? (?:de |da |d[’\'])([A-ZÁÉÍÓÚÀ][\w-]+)',quote)
        if institution and agg.geografia.CITY_KEYS.get(estilos.norm(institution[1])):
            sites.append((score,quote,quote))
        elif known and (not re.fullmatch(r'universi\w*|campus',m[0],re.I)
                      or re.search(r'\b(?:acog\w*|acoll\w*|celebr\w*|tindrà lloc|organiza\w*|convoca\w*|invita\w*)\b',quote,re.I)
                      or re.search(r'\b(?:Lugar|Lloc): Campus [A-ZÀ-Ý][\w-]+ [A-Z]{2,8}\b',quote)):
            sites.append((score,quote,ediciones.Markup(url,'centro universitario español')))
    if sites:
        _,quote,country = max(sites,key=lambda site:site[0])
        return None,dict(country=('ES',country),modality=('presencial',quote))
    if known:
        # La sigla solo es prueba del organizador cuando coincide con el dominio
        # del censo y es sujeto del verbo. No convertir una mención en una sede.
        names = [re.escape(known)]
        acronym = campuses().get(domain(url),'').split('.')[0].upper()
        if 3<=len(acronym)<=8:names.append(re.escape(acronym))
        owner = r'\b(?:'+'|'.join(names)+r')\b'
        organizer = re.search(owner+r' (?:organiza|organitza|acoge|acogerá|convoca|hosts)\b',text)
        if organizer and (physical:=re.search(r'\b(?:presencial|in person|aurrez aurre)\b',text,re.I)):
            return None,dict(country=('ES',organizer[0]),modality=('presencial',physical[0]))


@dataclass
class Candidate:
    title: str
    text: str
    score: int
    missing: tuple
    scope: dict | None
    dates: tuple | None
    place: tuple | None
    day: str | None
    proof: object


def article_text(body,original):
    """Un salto separa fragmentos entre los que se ha eliminado HTML visible."""
    parts = []
    cursor = 0
    for node in body.stripped_strings:
        value = ' '.join(node.split())
        position = original.find(value,cursor)
        if parts:parts.append(' ' if position==cursor+1 else '\n')
        parts.append(value)
        if position>=0:cursor = position+len(value)
    return ''.join(parts)


def assess(doc,day,label='',organizations=None,*,article=None,past=False):
    """Ficha completa, Candidate para revisión o None ante veto o asunto ajeno."""
    url,original,soup = doc
    if article is None:
        title = headline(soup,label)
        body,stamps = content(soup,title),editorial(soup)
    else:title,body,stamps = article
    if body is None or len(title)>350 or len(stamps)>1:return
    if not title:
        event,_ = agg.structured(soup,url)
        if not event or not isinstance(event.get('name'),str):return
        title = event['name']
    day = next(iter(stamps),None) or day
    if day and day>str(descubrir.today()):return
    proof = stamps.get(day)
    footer = [student.plain(f) for f in soup.select('footer,[role=contentinfo],[class$="-footer"]')]
    for node in body.select(PUBLISHED+',time.updated,[itemprop=dateModified],.updated,.related,.sidebar,aside,form,nav,footer,[role=contentinfo],[class$="-footer"]'):
        node.decompose()
    text = article_text(body,original)
    # Omitir el menú previo y las tarjetas posteriores, sin reconstruir el título.
    position = text.find(title)
    if position>120 and not fechas.EXPRESSION.search(text[:position]):text = text[position:]
    text = re.split(r'\b(?:próximos eventos|más noticias|últimas noticias|noticias relacionadas|related news)\b',text,flags=re.I)[0]
    signals = classify(title,text)
    if (agg.CANCELLED.search(text) or ediciones.withdrawn({},text) or NOISE.search(title)
            or agg.REPORT.search(title) or REPORT.search(title) or REPORT.search(text[:210])
            or re.search(r'\b(?:EFE|Europa Press|agencia de noticias)\b',original,re.I)):return
    if re.search(r'\b(?:multisede|multicampus|doble sede|varias sedes|h[ií]brid[oa]|dos sesiones|curso de pago|'
                 r'(?:precio|coste|tarifa|matrícula|inscripción)\b[^.]{0,20}[1-9]\d*\s*(?:€|euros))',text,re.I):return
    if agg.paid_course_risk(title,text):return
    if re.search(r'\b(?:exclusivamente|[úu]nicamente|solo|només|só|only)\s+'
                 r'(?:(?:para|per|a|for|el|los|la|las|els|tots|personal) ){0,3}'
                 r'(?:docent\w*|investigador\w*|profes\w*|PDI|PAS|empres\w*|staff|teachers?)\b',text,re.I):return
    # Sesiones simultáneas, sedes dobles y modalidades incompatibles no son una
    # convocatoria individual. Tampoco una de las fechas aisladas de una lista.
    if re.search(r'\b(?:modalidades?[^.;]{0,32}online[^.;]{0,65}presencial|'
                 r'presencial[^.;]{0,40}y online|dos sedes|en cada sede)\b',text,re.I):return
    if body.select_one('[itemprop=eventStatus]:not([content$=EventScheduled]):not([href$=EventScheduled])'):return
    for pair in re.finditer(r'\ben ((?:[AL]a? )?[A-ZÁÉÍÓÚ][\w-]+) (?:y|i|e) ([A-ZÁÉÍÓÚ][\w-]+)\b',text):
        if all(estilos.norm(name) in agg.geografia.CITY_KEYS for name in pair.groups()):return
    if (event:=agg.structured(soup,url)[0]):
        campus = bool(event.get('url') and (not body.find('h1') and not body.find('article')
                      or cobertura.institution(None,url) and isinstance(event.get('name'),str)
                      and estilos.norm(event['name'])==estilos.norm(title)))
        result = agg.extract(doc,campus=campus,organizations=organizations,past=past)
        if result and not result[2] and result[0]['start']>(day or '') and (
                result[0]['start']>str(descubrir.today()) or past and result[0]['end']<str(descubrir.today())):
            item,fields,_ = result
            if campus and not classify(item['name'],str(event.get('description',''))).practice:
                if isinstance(fields['eligibility'][1],ediciones.Markup) and fields['eligibility'][1].raw==url:return
            item['occurrence'] = item['url']
            fields['occurrence'] = fields['url']
            if 'modality' in fields:item['modality'] = fields['modality'][0]
            return result
        return
    if signals.score<1:return
    scope = audience(url,title,text,body,organizations,signals)
    if not scope and (agg.RESERVED.search(text) or RESTRICTED.search(text)):return
    # La cabecera puede estar fuera del article. No combinar citas de nodos disjuntos.
    dated = text if text.startswith(title) else title+'\n'+text
    dates,conflict = fechas.choose(dated,day,proof,title,fechas.marked_dates(body,title),
                                  past=bool(past and scope and 'organizationId' in scope))
    if conflict:return
    place = phase_place(url,title,text,body,footer,scope or {})
    if dates:
        # Un dato estructurado contradictorio tampoco puede pasar a revisión.
        for attr,expected in zip(('startDate','endDate'),dates[:2]):
            for node in body.select(f'[itemprop="{attr}"]'):
                typed = descubrir.iso_day(node.get('datetime') or node.get('content'))
                if typed and typed!=expected:return
    name = event_name(title)
    missing = tuple(key for key,ok in (('topic',signals.score>=3),('audience',scope),('date',dates),
                                       ('location',place),('name',4<=len(name)<=165)) if not ok)
    if missing:
        if len(missing)<=2:
            return Candidate(title,text,signals.score,missing,scope,dates,place,day,proof)
        return

    start,end,fields = dates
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
    if any(isinstance(q,str) and q not in original for _,q in fields.values()):return
    return item,fields,[]


def notice(doc,day,label='',organizations=None,*,article=None):
    result = assess(doc,day,label,organizations,article=article)
    if not isinstance(result,Candidate):return result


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
    if re.search(r'\bjornadas de formación (?:de|para) representantes\b',label,re.I):return True
    if re.search(r'/eventos?/',href or '') and TECH.search(label):return True
    if re.search(r'\btaller\b',label,re.I):
        return bool(kind=='agenda' or re.search(r'/actividades/',href or '')
                    or re.search(r'\bpara (?:los )?estudiantes\b',label,re.I))
    return bool(re.search(r'\b(?:regresa|vuelve|nueva edici[oó]n)\b.{0,32}\bcampus\b.{0,60}\binnovaci[oó]n\b',label,re.I))


def student_index(c,source,doc):
    """Reutilizar la agenda que ya ha leído el canal verificado de un grupo del campus."""
    url,_,soup = doc
    if not re.search(r'/(?:actividades|agenda|eventos|noticias|noticies|activitats|events)/?$',urlsplit(url).path):return
    university = cobertura.institution(None,url)
    if not university or cobertura.lookup()[1].get(estilos.norm(source['university']))!=university:return
    setup(c)
    index(c,dict(kind='students',depth=0),url,soup,())


def index(c,row,url,raw,maps):
    kind = row['kind']
    if kind=='home':
        role = row['title'] if 'title' in row.keys() else ''
        if role=='students':
            # Solo el tablón de la sección. Los mapas y el RSS suelen ser los del portal entero.
            for k,target in channels(url,raw).items():
                if k in ('html','agenda') and target.startswith(url.rstrip('/')+'/'):
                    enqueue(c,target,k,url)
        elif role not in ('directory','structure'):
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
        if row['depth']<4 and role!='students':
            legacy = 0
            for child,target in dict.fromkeys(branches(url,raw,role)):
                if child=='centre':
                    legacy += 1
                    if legacy>5:continue
                enqueue(c,target,'home',url,row['depth']+1,child)
        if role in ('directory','structure'):return 'index'
    count = 0
    for child,href,label,day in entries(kind,url,raw):
        if kind=='students' and (child!='article' or not re.search(
                r'/(?:noticias?|eventos?|actividades|noticies|activitats|events?)/',href,re.I)):continue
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
        organizations = agg.verified_organizations(c,url)
        result = assess(doc,day,row['title'],organizations,article=(title,body,stamps),past=True)
        if isinstance(result,Candidate):
            # La sede es obligatoria para publicar, no para acreditar una actividad cerrada.
            if (result.missing==('location',) and result.dates[1]<str(descubrir.today())
                    and 'organizationId' in result.scope and title in text):
                import prosa
                ident,quote = result.scope['organizationId']
                start,end,fields = result.dates
                prosa.activity(c,ident,doc,title,quote,ediciones.Dates(start,end,fields['start'][1]))
            result = None
        result = save(c,doc,result,blocked)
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


def paced(rows):
    """Una ráfaga de una web con Crawl-delay alto no puede alargar todo el ciclo.

    Las filas sobrantes no se marcan como leídas y conservan su turno."""
    hosts = Counter(estilos.host(r['url']) for r in rows)
    limits = {}
    for host,n in hosts.items():
        if n<=PER_DOMAIN:continue
        try:pause = estilos.policy(host,allow=allowed).crawl_delay(estilos.AGENT) or 0
        except Exception:continue  # El fallo se registra al leer cada fila.
        if pause*n>SLOW:limits[host] = max(PER_DOMAIN,int(SLOW/pause))
    used = Counter()
    for row in rows:
        host = estilos.host(row['url'])
        used[host] += 1
        if used[host]<=limits.get(host,len(rows)):yield row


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
    rows = list(paced(rows))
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
