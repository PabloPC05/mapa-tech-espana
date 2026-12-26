"""Verificación diferida de portadas desde censos universitarios ya leídos."""
from datetime import datetime, timedelta
from time import monotonic
import re
from urllib.parse import urlsplit

import canales
import directorio
import descubridores
import estilos
import student
import turnos
from student import plain

BLOCK = re.compile(r'(?:^|\.)(?:instagram\.com|linkedin\.com|meetup\.com|telegram\.(?:me|org)|'
                   r't\.me|wa\.me|discord\.gg|best\.eu\.org|linktr\.ee|forms\.gle|facebook\.com|'
                   r'whatsapp\.com|soundcloud\.com|flickr\.com|github\.com|tiktok\.com|youtube\.com)\.?$')


def allowed(url):
    try:
        host = estilos.host(url)
        return (descubridores.allowed(url) and not BLOCK.search(host) and '@' not in url
                and directorio.kind(url) in ('website','ical'))
    except ValueError:
        return False


def setup(c):
    c.execute("""CREATE TABLE IF NOT EXISTS own_pages(
        org TEXT REFERENCES organizations, url TEXT, source TEXT, anchor TEXT, mode TEXT,
        seen TEXT, due TEXT, result TEXT, PRIMARY KEY(org,url))""")


def offer(c, org, url, source, anchor, mode):
    if not url or not allowed(url) or urlsplit(url).query or directorio.kind(url) != 'website':
        return
    c.execute("""INSERT INTO own_pages VALUES(?,?,?,?,?,?,NULL,NULL)
        ON CONFLICT(org,url) DO UPDATE SET seen=excluded.seen,source=excluded.source,
        anchor=excluded.anchor,mode=excluded.mode""", (org, url, source, anchor, mode, student.now()))


def links(src, page):
    """El título y el enlace proceden de la misma tarjeta, nunca de todo el índice."""
    layout = src.get('registry')
    if layout == 'clubs':
        for h in page.select('#form_clubs .media-body > h2.media-heading'):
            a = h.parent.select_one('a[aria-label="Website"][href]')
            first = h.find('a', href=True)
            if a and first and first['href'].strip() == a['href'].strip():
                name = re.sub(r' (?:SC|MC|MIX)$', '', plain(first), flags=re.I)
                yield name, a, 'portal' if a['href'].startswith('https://ieconnects.ie.edu/') else 'link'
    elif layout == 'panels':
        for panel in page.select('#central [role=tabpanel][id]'):
            tab = panel.find_previous_sibling()
            title = tab and tab.find('a', href='#'+panel['id'])
            if title:
                for a in panel.select('p > a[href^="http"]'):
                    if plain(a.parent).startswith('Web: '):
                        yield plain(title), a, 'link'
    elif layout == 'tabs':
        for card in page.select('.marcoLiso'):
            h = card.select_one('.marcoParrafo > h2')
            if h:
                for a in card.select('a[href^="http"]'):
                    if re.match(r'^(?:Página )?web\s*:', plain(a.parent), re.I) or plain(a).startswith('https://'):
                        yield plain(h), a, 'link'
    elif src['adapter'] == 'ceet':
        for card in page.select('.tmm_socios .tmm_member'):
            parts = [card.select_one(cls) for cls in ('.tmm_names','.tmm_job','.tmm_desc')]
            a = card.select_one('.tmm_scblock a[href*="delegacion"]:has(img[src$="/website.png"])')
            if a and all(parts):
                yield ' '.join(map(plain, parts)), a, 'portal'
    elif src.get('northeast') == 'missions':
        for h in page.select('.noticia a[href] .caixa_assoc > h3.assoc'):
            yield plain(h), h.find_parent('a'), 'detail'
    elif src.get('northeast') == 'roster':
        for a in page.select('h4.card-text > a[href], .upv-tarjeta > a[title][href]'):
            yield plain(a), a, 'detail' if a.h3 else 'link'


def guesses(name, base):
    # Solo siglas declaradas, nunca abreviaturas inventadas ni datos de contacto.
    if m := re.search(r'\(([A-Z]{5,12})\)$', name):
        yield 'https://'+m[1].lower()+'.org/'
    if estilos.host(base) == 'www.uc3m.es' and (m := re.fullmatch(r'([A-Z]{5,12}) \([A-Z ]+ UC3M\)', name)):
        yield 'https://'+m[1].lower()+'uc3m.es/'


def collect(c, src, doc):
    url, _, page = doc
    if not (src['adapter']=='ceet' or src['adapter']=='directory' and src.get('university')):
        return
    setup(c)
    rows = dict(c.execute("""SELECT name,id FROM organizations o WHERE source_url=? AND status='active'
        AND NOT EXISTS(SELECT 1 FROM organization_channels WHERE organization_id=o.id
                       AND coalesce(adapter,'')!='campus_portal')""", (url,)))
    if not rows:
        return
    offered = set()
    for name, a, mode in links(src, page):
        if name not in rows:
            continue
        target = directorio.target(a, url)
        if not target or not allowed(target) or (mode=='detail' and estilos.host(target)!=estilos.host(url)):
            continue
        offer(c, rows[name], target, url, a['href'].strip(), mode)
        offered.add(name)
    for name, org in rows.items():
        if name not in offered and name in doc[1]:
            for target in guesses(name, url):
                offer(c, org, target, url, None, 'guess')


def detail(c, row, doc):
    url, _, page = doc
    if (estilos.host(url) != estilos.host(row['source']) or not page.title or
            not plain(page.title).casefold().startswith(row['name'].casefold())):
        return False
    for a in page.select('main .entry-content p > a[href], .noticia-maximized .fa-globe + a[href]'):
        target = directorio.target(a, url)
        if not target or not allowed(target) or not plain(a):
            continue
        domain = canales.normalized_host(target)
        if not (directorio.WEB.fullmatch(plain(a)) or plain(a).rstrip('/') == target.rstrip('/') or
                plain(a).lower().removeprefix('www.').rstrip('/') == domain):
            continue
        if domain == canales.normalized_host(url):
            continue
        student.proof(c,'organization',row['org'],(row['source'],row['anchor'],'a[href]'),
                      'detail',row['url'],row['anchor'])
        offer(c, row['org'], target, url, a['href'], 'link')
        return True
    return False


def identity(row, doc):
    url, text, page = doc
    if not page.title or not page.body or not plain(page.body) or not allowed(url) or urlsplit(url).query:
        return
    title = plain(page.title)
    name = row['name']
    university = row['university']
    site = canales.normalized_host(url)
    original = canales.normalized_host(row['url'])
    if row['mode'] == 'portal':
        if site != original:
            return
        if site == 'ieconnects.ie.edu':
            if (re.fullmatch(r'(?:About|Home) - '+re.escape(name)+r'(?: MIX| MC| SC)? \| IE University', title, re.I)
                    and re.fullmatch(r'/[\w-]+/home/',urlsplit(url).path)):
                return title
        elif (name.startswith('Delegación de Estudiantes ') and 'Delegación de Estudiantes' in title
              and university and university in text and 'delegacion' in urlsplit(url).path):
            return title
        return
    if row['mode'] == 'guess':
        token = re.search(r'\(([A-Z]{5,12})\)$',name)
        short = token[1] if token else name.split()[0]
        if (site == original and university and university in text
                and re.match(re.escape(short)+r'\b',title,re.I) and re.search(r'\basociación\b',text,re.I)):
            return title
        return
    # Una migración de alojamiento exige título y universidad en la nueva página.
    campus = estilos.host(row['source']).rstrip('.').split('.')[-2:][0].upper()
    here = university and (university in text or (len(campus)>=3 and re.search(r'\b'+re.escape(campus)+r'\b',text)))
    if site != original and not here:
        return
    short = re.sub(r' \([A-Z]+\)$','',name).removeprefix('Associació ')
    short = short.split('. ')[0].replace(' Bcn ', ' Barcelona ')
    if len(short) < 4 or ('. ' in name and not here):
        return
    if here and short.endswith(' '+campus) and title == short.removesuffix(' '+campus):
        return title
    if here and len(short)>=6:
        for heading in page.select('h1,h2', limit=12):
            if plain(heading).casefold() == (short+' '+campus).casefold():
                return plain(heading)
    if here and title.endswith(' | ESN') and short.startswith('ESN '):
        if match := re.search(re.escape(short), text, re.I):
            return match[0]
    if not title:
        return
    candidate = re.split(r' [|·–—] | - ',title)[0]
    if here and candidate.casefold() == (short+' '+campus).casefold():
        return title
    if (estilos.norm(candidate) == estilos.norm(short) or
            here and len(short) >= 8 and estilos.norm(title).startswith(estilos.norm(short))):
        return title


def verify(c, row, doc):
    if row['mode']=='detail':
        return detail(c, row, doc)
    url, text, _ = doc
    title = identity(row, doc)
    if not title or title not in text:
        return False
    if any(directorio.canonical(existing)==directorio.canonical(url) for existing, in c.execute(
            "SELECT url FROM organization_channels WHERE kind='website' AND organization_id<>?", (row['org'],))):
        return False
    org = row['org']
    portal = row['mode']=='portal'
    if c.execute('SELECT 1 FROM organization_channels WHERE organization_id=? AND url<>?',(org,url)).fetchone():
        return False
    student.proof(c,'organization',org,(url,title,None),'channel',url,title)
    if row['anchor']:
        student.proof(c,'organization',org,(row['source'],row['anchor'],'a[href]'),
                      'channelLink',row['url'],row['anchor'])
    else:
        uni = row['university']
        student.proof(c,'organization',org,(url,uni,None),'university',uni,uni)
    student.channel(c,org,url,row['source'] if row['anchor'] else url,'campus_portal' if portal else 'own_website')
    if portal:
        c.execute('UPDATE organization_channels SET last_ok=?,next_check_at=? WHERE organization_id=? AND url=?',
                  (student.now(), (datetime.fromisoformat(student.now())+timedelta(days=27)).isoformat(), org, url))
    c.execute('UPDATE organizations SET website=coalesce(website,?) WHERE id=?',(url,org))
    return True


def refresh(c):
    setup(c)
    now = datetime.fromisoformat(student.now())
    c.execute("DELETE FROM own_pages WHERE julianday(?)-julianday(seen)>45",(now.isoformat(),))
    pending = c.execute("""SELECT p.*,o.name,u.name university FROM own_pages p
        JOIN organizations o ON p.org=o.id LEFT JOIN universities u ON u.id=o.university_id
        WHERE o.status='active' AND (due IS NULL OR due<=?)
        AND NOT EXISTS(SELECT 1 FROM organization_channels WHERE organization_id=p.org
                       AND (adapter!='campus_portal' OR NOT enabled))
        ORDER BY due IS NOT NULL, due, mode='guess', seen, p.rowid""",(now.isoformat(),))
    batch = []
    hosts = set()
    for row in pending:
        host = estilos.host(row['url'])
        if host not in hosts and allowed(row['url']):
            hosts.add(host)
            batch.append(dict(row))
        if len(batch)==4:
            break
    # Reservar el turno antes de leer. Si un host agota los 12 s, el resto de
    # la cola avanza y los resultados pendientes conservan su verificación.
    c.executemany("UPDATE own_pages SET due=? WHERE org=? AND url=?",
                  [((now+timedelta(hours=turnos.HOURS)).isoformat(),r['org'],r['url']) for r in batch])
    try:
        with turnos.until(monotonic()+12):
            for row, doc in turnos.read(batch, lambda r: student.document(r['url'],allow=allowed)):
                if isinstance(doc, Exception):
                    result = 'error'
                else:
                    result = 'verified' if verify(c, row, doc) else 'mismatch'
                days = {'guess':30, 'portal':27}.get(row['mode'],14)
                c.execute('UPDATE own_pages SET due=?,result=? WHERE org=? AND url=?',
                          ((now+timedelta(days=days)).isoformat(),result,row['org'],row['url']))
    except turnos.Deferred:
        turnos.check()
