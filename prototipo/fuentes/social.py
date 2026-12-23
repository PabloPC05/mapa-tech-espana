"""Perfiles enlazados en la portada verificada. Sin historial de mensajes ni autores."""
from collections import defaultdict
from dataclasses import dataclass
from datetime import date, datetime, timedelta
import json
import re
from urllib.parse import urlsplit
from zoneinfo import ZoneInfo

from bs4 import BeautifulSoup
import canales
import descubrir
import ediciones
import estilos
import evidencia
import panorama
import prosa
import student

# Instancias comprobadas individualmente. No son intercambiables sus condiciones.
PROFILE = re.compile(r'https://(?:bsky\.app/profile/([a-z0-9-]+(?:\.[a-z0-9-]+)+)|'
                     r'(mastodon\.social|masto\.es)/@([a-zA-Z0-9_]+))/?')
LIMIT = 20
PROFILES_PER_CYCLE = 6


def profiles(c, src, doc):
    """Solo perfiles de la entidad, nunca enlaces en una noticia, socio o firma."""
    base, _, page = doc
    if src.get('depth') or src.get('slug') or not page or src.get('adapter')!='website':
        return
    if canales.canonical(base)!=canales.canonical(src['url']):
        return
    org = src['organization_id']
    if (not src.get('own_domain') or urlsplit(base).path.strip('/')) and not c.execute("""SELECT 1 FROM organizations WHERE id=?
            AND website=? AND NOT EXISTS(SELECT 1 FROM organization_channels
            WHERE organization_id<>? AND url=? AND enabled)""",(org,src['url'],org,src['url'])).fetchone():
        return
    found = defaultdict(dict)
    for a in page.select('a[href]'):
        match = PROFILE.fullmatch(a['href'])
        if not match or a.find_parent(['article','blockquote','main']) or a.has_attr('download'):
            continue
        service = 'bluesky' if match[1] else 'mastodon'
        if not ('me' in a.get('rel',[]) or a.find_parent(['header','aside','footer','nav'])):
            continue
        if any(re.search('author|staff|team|speaker|ponent|miembro|partner|share|sponsor|patrocin|personal',
                         ' '.join(n.get('class',[]))+' '+n.get('id',''),re.I) for n in [a,*a.parents]):
            continue
        label = student.plain(a) or a.get('title') or a.get('aria-label') or ''
        if label.lower() not in (service,src['name'].lower()) and not (
                not label and ('me' in a.get('rel',[]) or a.select_one('[class*="'+service+'"]'))):
            continue
        found[service][a['href'].rstrip('/')] = a['href']
    for links in found.values():
        if len(links)!=1:
            continue
        url, raw = next(iter(links.items()))
        student.proof(c,'organization',org,(base,raw,'a[href] social'),'channel',url,raw)
        yield dict(src, url=url, adapter='social', depth=1, priority=1, home=base)


@dataclass(frozen=True)
class Post:
    url: str
    published: str
    text: str
    links: tuple


def api(url):
    raw, final = estilos.fetch(url,volatile=True)
    if final!=url:
        raise ValueError('API redirigida')
    return json.loads(raw)


def feed(profile):
    match = PROFILE.fullmatch(profile)
    if not match:
        raise ValueError('Perfil no admitido')
    actor, host, user = match.groups()
    if actor:
        data = api('https://public.api.bsky.app/xrpc/app.bsky.feed.getAuthorFeed?actor='+
                   actor+'&filter=posts_no_replies&limit='+str(LIMIT))
        for entry in data['feed'][:LIMIT]:
            p = entry['post']
            r = p['record']
            if ('reason' in entry or 'reply' in entry or 'reply' in r or p['author']['handle']!=actor
                    or r.get('$type')!='app.bsky.feed.post' or 'record' in r.get('embed',{})):
                continue
            prefix = 'at://'+p['author']['did']+'/app.bsky.feed.post/'
            if not p['uri'].startswith(prefix) or not re.fullmatch('[a-z0-9]+',p['uri'][len(prefix):]):
                continue
            links = [f['uri'] for facet in r.get('facets',[]) for f in facet.get('features',[])
                     if f.get('$type')=='app.bsky.richtext.facet#link']
            if external := r.get('embed',{}).get('external'):
                links.append(external['uri'])
            yield Post(profile+'/post/'+p['uri'][len(prefix):],r['createdAt'],r['text'],tuple(links))
    else:
        root = 'https://'+host+'/api/v1/accounts/'
        account = api(root+'lookup?acct='+user)
        if account['url']!=profile or not account['id'].isdigit() or account.get('moved'):
            raise ValueError('Cuenta sin verificar')
        rows = api(root+account['id']+'/statuses?exclude_replies=true&exclude_reblogs=true&limit='+str(LIMIT))
        for p in rows[:LIMIT]:
            if (p['visibility']!='public' or p.get('reblog') or p.get('in_reply_to_id') or p.get('quote')
                    or p.get('sensitive') or p['account']['id']!=account['id']
                    or not p['id'].isdigit() or p['url']!=profile+'/'+p['id']):
                continue
            body = BeautifulSoup(p['content'],'html.parser')
            links = tuple(a['href'] for a in body.select('a[href]:not(.mention):not(.hashtag)'))
            yield Post(p['url'],p['created_at'],body.get_text('\n',strip=True),links)


# Las expresiones relativas se interpretan en la fecha civil del mensaje, jamás en
# la del rastreo. Si el día difiere entre península y Canarias, no se presupone zona.
WEEK = r'(?:lunes|martes|miércoles|jueves|viernes|sábado|domingo|mércores|luns|xoves|venres)'
WHEN = re.compile(r'\b(?:(?:(?P<week>'+WEEK+r'),?\s+)?(?P<day>\d{1,2})'+evidencia.DE+
                  r'(?P<month>'+evidencia.MONTH+r')(?:'+evidencia.YEAR_LINK+r'(?P<year>20\d\d))?'
                  r'|(?P<relative>mañana|este '+WEEK+r'))\b',re.I)
CONTEXT = re.compile(r'(?:📆|📅|\bfecha\s*:|\bnueva fecha\s*:|\bhoy,? d[ií]a|'
                     r'\b(?:será|se celebrará|tendrá lugar|organizamos) el|\bpara el)\s*$',re.I)
ACTION = re.compile(r'^\s*(?:,? a las \d\d?:\d\d,? )?(?:tenemos|haremos|organizamos|impartimos)\b',re.I)
CLOCK = re.compile(r'🕐\s*('+prosa.HOUR+r'(?:\s*[-–]\s*'+prosa.HOUR+r')?)(?![\d:])')


def day_of(text, published):
    stamp = datetime.fromisoformat(published.replace('Z','+00:00'))
    if stamp.tzinfo is None:
        return
    today = stamp.astimezone(ZoneInfo('Europe/Madrid')).date()
    if (today!=stamp.astimezone(ZoneInfo('Atlantic/Canary')).date()
            or ediciones.TENTATIVE.search(text) or re.search(r'\d[./-]\d|(?<![:\d])\d{1,2}\s*(?:al|y|o|[-–])\s*\d',text,re.I)):
        return
    matches = list(WHEN.finditer(text))
    if len(matches)!=1:
        return
    m = matches[0]
    left,right = ediciones.context(text,m)
    if ediciones.EXCLUDE.search(left) or re.match(r'\s*(?:cierre|límite|fin de|inscri|registro)',right,re.I):
        return
    if not (CONTEXT.search(left) or prosa.LABEL.search(left) or ACTION.match(right)
            or m['relative'] and prosa.OWN.search(left) and prosa.ACT.search(left)):
        return
    if m['relative']:
        if re.search(r'\b(?:pasado|por la|esta|cada|de la)\s*$',left,re.I):
            return
        if m[0].lower()=='mañana':
            day = today+timedelta(days=1)
        else:
            offset = prosa.WEEK.index(estilos.norm(m[0].split()[1]))%7-today.weekday()
            if offset<=0:
                return
            day = today+timedelta(days=offset)
    else:
        month = evidencia.MONTHS[m['month'].lower().rstrip('.')]
        year = int(m['year']) if m['year'] else today.year+int((month,int(m['day']))<(today.month,today.day))
        day = date(year,month,int(m['day']))
        if m['week'] and prosa.WEEK.index(estilos.norm(m['week']))%7!=day.weekday():
            return
        if not m['year'] and (day-today).days>120:
            return
        if re.search(r'\bhoy\b',left,re.I) and day!=today:
            return
    if day<today:
        return
    return ediciones.Dates(str(day),str(day),m[0])


SKIP = re.compile(r'\b(?:oferta|empleo|prácticas|asignatura|examen|tutoría|docencia|'
                  r'patrocina|nos envían|nos hacemos eco|reenvío|difusión|inscripciones cerradas|'
                  r'apuntes|sorteo|becas?|convocatoria de plazas|gracias a|ganadores|gañadores)\b',re.I)
TITLE = re.compile(r'\b(?:taller|charla|curso|hackath[oó]n|ctf|seminario|encuentro|workshop|'
                   r'hacktoberfest|jornada)\b[^.,;!?\n📆📅]{0,88}',re.I)
CHANGE = re.compile(r'\b(cancelamos|se cancela|cancelad[ao]|aplazamos|se aplaza|aplazad[ao]|nueva fecha|reprogramamos|cambio de fecha)\b',re.I)
EXTRA = re.compile(r'\b(?:coorganizamos (?:un (?:pequeño |pequeno )?evento|un taller)|tenemos (?:un |una )?(?:taller|charla)|'
                   r'haremos un taller|tendremos un taller)\b',re.I)


def title_of(text):
    match = TITLE.search(text)
    if not match:
        return
    title = re.split(r'\s+(?:en |el |este |a las |para el |mañana\b|fecha:|con |por |'
                     r'se cancela|se aplaza|cancelad[ao]|aplazad[ao]|queda |ha sido |nueva fecha|cambio de fecha)',match[0],flags=re.I)[0].strip(' :')
    if (len(title)<8 or (match.end()<len(text) and text[match.end()].isalnum())
            or re.search(r'\b[A-ZÁÉÍÓÚÑ][a-záéíóúñ]+ [A-ZÁÉÍÓÚÑ][a-záéíóúñ]+\b',title)
            or re.search(r'[@/]|\d{5}|\b(?:ponente|profesor|impartid[ao]|teléfono|contacto|a cargo de|imparte|autor)\b',title,re.I)):
        return
    return title


def irrelevant(text):
    return prosa.OTHER.search(text) or prosa.REPORT.search(text) or SKIP.search(text)


def details(src, post):
    for url in dict.fromkeys(post.links):
        if not isinstance(url,str) or not url.startswith('https://') or re.search(r'[@\s\\]',url):
            continue
        if urlsplit(canales.canonical(url)).query:
            continue
        link = canales.linked(src,src['home'],url.split('?')[0],priority=0)
        if not link:
            continue
        path = urlsplit(url).path
        if link['kind'] in canales.PLATFORMS.values():
            if not (re.search(r'/(?:events|e)/[^/]+',path) or
                    link['kind']=='luma' and re.fullmatch('/[a-zA-Z0-9_-]+/?',path)):
                continue
        elif not (canales.EVENT.search(path) or prosa.ACT.search(post.text) and path.strip('/')):
            continue
        yield link


def review(c, src, post):
    student.hold(c,'event',post.url,'ambiguous_social',
                 dict(organization=src['organization_id'],published=post.published))


def ingest(c, src, post):
    text = post.text
    if irrelevant(text):
        return
    change = CHANGE.search(text)
    if not change:
        links = list(details(src,post))
        if links:
            yield from links[:2]
            return
    title = title_of(text)
    if not title:
        if change or (prosa.OWN.search(text) and prosa.ACT.search(text)):
            review(c,src,post)
        return
    own = prosa.author(src,title,text,True)
    if not own and not prosa.ROLE.search(text) and not re.search(
            r'\b(?:organiza|organizan|promueve|organizado|organizada|ofrece|a cargo de)\b',text,re.I):
        match = EXTRA.search(text)
        if match and not re.search(r'\b(?:no|nunca|ni)\b[^!?]{0,50}$',text[:match.start()],re.I):
            own = match[0]
    if not (own or change):
        return
    org = src['organization_id']
    fields = {'publishedAt':(post.published,post.published)}
    # La URL de la publicación y su instante son campos de la API. Nunca pasar
    # a proof() el JSON, el cuerpo completo, los enlaces personales ni los autores.
    if change:
        if (re.search(r'\b(?:no|nunca|si|quizá|podría)\b|\?',text,re.I) or prosa.ROLE.search(text)
                or len(CHANGE.findall(text))!=1 or len(TITLE.findall(text))!=1):
            return review(c,src,post)
        rows = [r for r in c.execute("""SELECT e.*,max(json_extract(v.value_json,'$')) published
              FROM events e JOIN evidence v ON v.event_id=e.id AND v.field_path='publishedAt'
              WHERE e.organization_id=? AND e.status='active' GROUP BY e.id""",(org,))
              if r['source_url'].startswith(src['url']+'/') and estilos.norm(r['name'])==estilos.norm(title)]
        if (len(rows)!=1 or rows[0]['state']=='cancelled'
                or datetime.fromisoformat(rows[0]['published'].replace('Z','+00:00')) >=
                   datetime.fromisoformat(post.published.replace('Z','+00:00'))):
            return review(c,src,post)
        old = rows[0]
        fields['notice'] = (title,title)
        fields['change'] = (change[0],change[0])
        if re.search('cancel|aplaz',change[0],re.I):
            if WHEN.search(text) or evidencia.DATE_CLUE.search(text.replace(title,'')):
                return review(c,src,post)
            state = 'EventCancelled' if 'cancel' in change[0].lower() else 'EventPostponed'
            doc = (post.url,'\n'.join(q for _,q in fields.values()),None)
            canales.change(c,org,old['source_url'],dict(name=title),state,doc)
            student.proof(c,'event',old['id'],doc,'publishedAt',post.published,post.published)
            return
    elif re.search(r'cancel|aplaz|pospuest|suspendid|reprogram|dos turnos|otra (?:sesión|de \d)|'
                   r'otra por la tarde|varias sesiones',text,re.I):
        return review(c,src,post)
    d = day_of(text,post.published)
    if not d or any(y!=d.start[:4] for y in re.findall(r'\b20\d\d\b',title)):
        return review(c,src,post)
    if d.end<str(descubrir.today()):
        return
    fields.update(start=(d.start,d.citation),end=(d.end,d.citation))
    clocks = list(CLOCK.finditer(text))
    if len(clocks)+len(prosa.CLOCK.findall(text))>1:
        return review(c,src,post)
    if clocks:
        # Aplicar las mismas reglas de intervalo y guardar la etiqueta original.
        clock = clocks[0]
        if ediciones.EXCLUDE.search(ediciones.context(text,clock)[0]):
            return review(c,src,post)
        _,times = next(prosa.sessions('Hora: '+clock[1],d))
        fields.update({key:(value,clock[0]) for key,(value,_) in times.items()})
    else:
        _,times = next(prosa.sessions(text,d))
        fields.update(times)
    if not change:
        category = 'Meetups' if re.match('hacktoberfest',title,re.I) else panorama.category(title)
        fields.update(name=(title,title),type=(category,title),
                      eligibility=('organizer',own),organizer=(src['name'],own),
                      url=(post.url,ediciones.Markup(post.url,'URL de la publicación')))
        fields.update(prosa.location(BeautifulSoup('','html.parser'),text))
    doc = (post.url,'\n'.join(dict.fromkeys(q for _,q in fields.values() if isinstance(q,str))),None)
    if change:
        item = json.loads(old['payload'])
        item['url'] = post.url
        fields.update(name=(item['name'],title),eligibility=('organizer',change[0]),
                      organizer=(src['name'],change[0]),
                      url=(post.url,ediciones.Markup(post.url,'URL de la publicación')))
        for key in ('startAt','endAt','postponed'):
            item.pop(key,None)
        item.update({k:v for k,(v,_) in fields.items() if k in ('start','end','startAt','endAt','publishedAt')})
        student.save_event(c,old['id'],item,org,doc,fields,from_channel=True)
    else:
        # Un recordatorio con URL distinta no resucita un acto cancelado.
        if c.execute("""SELECT 1 FROM events WHERE organization_id=? AND state='cancelled'
                AND name=? COLLATE NOCASE AND start=?""",(org,title,d.start)).fetchone():
            return
        prosa.save(c,src,doc,fields,'')


def parse(c,src,posts):
    """Ventana móvil acotada. Releer cambios sin conservar los mensajes."""
    c.execute('''CREATE TABLE IF NOT EXISTS social_window(
              organization_id TEXT, profile TEXT, fingerprints TEXT,
              PRIMARY KEY(organization_id,profile))''')
    key = src['organization_id'],src['url']
    previous = c.execute('SELECT fingerprints FROM social_window WHERE organization_id=? AND profile=?',key).fetchone()
    seen = set(json.loads(previous[0])) if previous else set()
    now = datetime.fromisoformat(student.now())
    current = []
    for post in sorted(posts,key=lambda p:p.published):
        published = datetime.fromisoformat(post.published.replace('Z','+00:00'))
        if not published.tzinfo or not timedelta(0)<=now-published<=timedelta(days=90):
            continue
        fingerprint = student.key(post.url,post.published,post.text,post.links)
        current.append(fingerprint)
        if fingerprint in seen:
            # Una ficha pudo quedar fuera del cupo o fallar. La cola común
            # conserva su propio plazo de reintento, independiente del mensaje.
            if post.links and not (irrelevant(post.text) or CHANGE.search(post.text)):
                yield from list(details(src,post))[:2]
            continue
        c.execute('SAVEPOINT social_post')
        try:
            links = list(ingest(c,src,post))
        except ValueError:
            c.execute('ROLLBACK TO social_post')
            review(c,src,post)
        else:
            yield from links
        finally:
            c.execute('RELEASE social_post')
    c.execute('INSERT OR REPLACE INTO social_window VALUES(?,?,?)',(*key,json.dumps(current)))


def prefer_details(c):
    """La web y el perfil pueden llegar en cualquier orden y con títulos distintos."""
    def subject(name):
        return estilos.norm(re.sub(r'^(?:(?:taller|charla) de |introducción a )+', '', name, flags=re.I))

    rows = c.execute("""SELECT p.id,p.name,e.name FROM events p JOIN events e
        ON p.organization_id=e.organization_id AND p.start=e.start
        WHERE p.status='active' AND e.status='active'
        AND json_extract(p.payload,'$.publishedAt') IS NOT NULL
        AND (p.start_at IS NULL OR e.start_at IS NULL OR substr(p.start_at,12,5)=substr(e.start_at,12,5))
        AND json_extract(e.payload,'$.publishedAt') IS NULL""").fetchall()
    for ident,title,other in rows:
        if subject(title)==subject(other):
            c.execute("UPDATE events SET status='archived',status_reason='duplicate' WHERE id=?",(ident,))
            c.execute('DELETE FROM activity WHERE event_id=?',(ident,))
