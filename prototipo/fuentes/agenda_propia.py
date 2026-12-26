"""Programas y publicaciones fechadas en webs de colectivos ya verificados."""
from datetime import date
import re
from urllib.parse import urljoin

import canales
import descubrir
import ediciones
import estilos
import evidencia
import geografia
import prosa
import student
from student import plain

STOP = re.compile(r'\b(?:cancel\w*|aplazad\w*|pospuest\w*|suspendid\w*|postponed|tentative|provisional|rescheduled)\b', re.I)


def posts(c, src, doc):
    """Una entrada propia acredita publicación. Nunca se fecha el acto con ella."""
    url, _, page = doc
    latest = None
    for stamp in page.select('article time.entry-date[datetime], article .article-time time[datetime], '
                             'time.wp-block-latest-posts__post-date[datetime], .fecha-noticia time[datetime], '
                             '.tarjeta__overlay time[datetime]', limit=50):
        if 'updated' in stamp.get('class', []) and 'published' not in stamp.get('class', []):
            continue
        card = stamp.find_parent(['article', 'li']) or stamp.find_parent('a')
        if not card:
            continue
        heading = card.select_one('h2,h3,h4,.article-title,.wp-block-latest-posts__post-title') or card.find('a')
        if not heading:
            continue
        link = heading.find('a', href=True) or heading.find_parent('a', href=True)
        if heading.name == 'a':
            link = heading
        if not link or not link.get('href') or not plain(heading):
            continue
        try:
            target = urljoin(url, link['href'])
            if canales.normalized_host(target) != canales.normalized_host(url) or canales.canonical(url) == canales.canonical(target):
                continue
            day = date.fromisoformat(stamp['datetime'].split('T')[0])
        except ValueError:
            continue
        if day <= descubrir.today() and (not latest or day > latest[0]):
            latest = day, plain(heading), str(stamp), link['href']
    if latest:
        day, title, raw, href = latest
        # Solo el título, fecha y enlace, sin la firma ni el resto del artículo.
        prosa.activity(c, src['organization_id'], (url, title, None), title,
                       ediciones.Markup(href, 'a[href]'),
                       ediciones.Dates(str(day), str(day), ediciones.Markup(raw, 'time[datetime]')))


def save(c, src, doc, name, city, when, owner, category, target=None):
    if not city or not 4 <= len(name) <= 165 or STOP.search(name) or prosa.OTHER.search(name):
        return
    try:
        start, end = evidencia.interval(when)
    except ValueError:
        return
    if end < descubrir.today():
        return
    fields = dict(name=(name, name), city=(city[0], city[1]), type=category,
                  start=(str(start), when), end=(str(end), when),
                  organizer=(src['name'], owner), eligibility=('organizer', owner),
                  url=target or (doc[0], ediciones.Markup(doc[0], 'URL final')))
    prosa.save(c, src, doc, fields, '')


def city(label):
    name = geografia.CITY_KEYS.get(estilos.norm(label))
    if name:
        return name, label


def programme(c, src, doc, section):
    # La cabecera de la serie aporta público y sede, cada turno su fecha y título.
    url, _, page = doc
    title = section.find('h2')
    where = section.find('dt', string='Where')
    venue = where and where.find_next_sibling('dd')
    if not (title and venue and 'Workshops' in plain(title) and 'Open to all students' in plain(section)
            and page.title and plain(page.title).casefold().startswith(src['name'].casefold()+' ')
            and 'Our workshops' in plain(section.parent) and not STOP.search(plain(section))):
        return
    # https://www.esade.edu/es/conoce-esade/campus-servicios/sant-cugat
    campus = 'ESADE Sant Cugat'
    if not plain(venue).startswith(campus + ', Room '):
        return
    for row in section.select('li[data-date]'):
        stamp = row.find('time', datetime=True)
        label = row.find('span')
        if not label or not 4 <= len(plain(label)) <= 165 or not stamp or stamp['datetime'] != row['data-date']:
            continue
        try:
            day = date.fromisoformat(stamp['datetime'])
        except ValueError:
            continue
        month = 'Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec'.split()[day.month-1]
        if plain(stamp) != f'{day.day:02} {month}' or day.weekday() != 1 or 'Tuesdays' not in plain(section):
            continue
        # La fecha ISO no figura en el texto visible. Conservar su atributo exacto.
        when = ediciones.Markup(str(row), 'li[data-date] time[datetime]')
        if day >= descubrir.today():
            fields = dict(name=(plain(label), plain(label)), city=('Sant Cugat del Vallès', campus),
                          start=(str(day), when), end=(str(day), when), type=('Talleres', 'Workshops'),
                          organizer=(src['name'], 'Our workshops'), eligibility=('organizer', 'Open to all students'),
                          url=(url, ediciones.Markup(url, 'URL final')))
            prosa.save(c, src, doc, fields, '')
        else:
            prosa.activity(c, src['organization_id'], doc, plain(label), 'Our workshops',
                           ediciones.Dates(str(day), str(day), when))


def homepage(c, src, doc):
    url, text, page = doc
    for schedule in page.select('.season-programme'):
        if section := schedule.find_parent('section'):
            programme(c, src, doc, section)
    if STOP.search(text):
        return
    title = plain(page.h1) if page.h1 else ''
    block = page.h1 and page.h1.find_next_sibling()
    # Congreso con la sede y el intervalo inmediatamente bajo el título.
    if block and title.startswith('Congreso ') and block.name == 'p':
        place, sep, when = plain(block).partition(' | ')
        owner = re.search(r'Evento organizado por [^.!?]{1,100}\('+re.escape(src['name'])+r'\)', text)
        if sep and owner and when.lower().startswith('del '):
            save(c, src, doc, title, city(place), when, owner[0], ('Conferencias', 'Congreso'))
    # Una feria de edición única. El pie repite fecha y sede y declara al organizador.
    if block and page.footer and page.title and title.startswith('Feria de ') and (town := title.rpartition(' en ')[2]):
        owner = re.search(r'\borganizada por '+re.escape(src['name'])+r'\.', plain(page.footer), re.I)
        when = plain(block.p) if block.p else ''
        name = plain(page.title)
        if (owner and 'Modalidades de competición' in text and when and when in plain(page.footer) and town in plain(block)
                and re.fullmatch(r'.{2,65} 20\d\d', name) and name[-4:] in when):
            save(c, src, doc, name, city(town), when, owner[0], ('Competiciones', 'Modalidades de competición'))
    # El anuncio del blog y la descripción anual deben referirse al mismo encuentro.
    for card in page.select('.tarjeta__contenido'):
        a = card.find_parent('a', href=True)
        if not a:
            continue
        announcement = re.search(r'El ([IVXLCDM]+ (Encuentro [^()]{6,95}) \([A-Z]+\)) tendrá lugar en '
                                 r'(?:la (?:hermosa )?ciudad de )?([^,]{3,45}), (del [^.]{8,40})\.', plain(a))
        if not announcement or prosa.OTHER.search(plain(a)):
            continue
        name, series, town, when = announcement.groups()
        owner = 'organizamos anualmente el '+series
        target = descubrir.public_url(a['href'], url)
        if owner in text and ('no '+owner).lower() not in text.lower() and target and canales.normalized_host(target) == canales.normalized_host(url):
            save(c, src, doc, name, city(town), when, owner, ('Conferencias', 'Encuentro'),
                 (target, ediciones.Markup(a['href'], 'a[href]')))


def courses(c, src, doc):
    """Una convocatoria y su sede en el mismo párrafo de la agenda del curso."""
    _, text, page = doc
    group = src['name'].partition(' (')[0]
    if STOP.search(text) or not page.title or not re.fullmatch(r'Curso 20\d\d/20\d\d \| Asociación '+re.escape(group), plain(page.title), re.I):
        return
    for p in page.select('p'):
        body = plain(p)
        if prosa.OTHER.search(body) or not re.search(r'\bAsociación '+re.escape(group)+r'\b', body, re.I):
            continue
        # Sede acreditada en https://geografiaehistoria.ucm.es/facultad.
        # El nombre de la universidad por sí solo no ubica sus otros campus.
        venue = 'Facultad de Geografía e Historia de la Universidad Complutense de Madrid'
        if 'que se celebrará en la '+venue not in body:
            continue
        m = re.match(r'((?:La Asociación|El Departamento) [^.]{3,135} (?:se complacen en|tienen? el placer de) presentar) '
                     r'(?:el|las) .{5,215} que se celebrará en la '+re.escape(venue)+
                     r',? (?:los días|el día) ([^.]+)\.', body)
        heading = p.parent.parent.find(['h3','h4','h5','h6'])
        if m and heading and m[2] in plain(p.parent).split(body)[0]:
            title = plain(heading)
            words = [word.strip('.,:').casefold() for word in title.split() if len(word)>5 and word!='Internacionales']
            if len(words)>=2 and all(word in body.casefold() for word in words):
                save(c, src, doc, title, ('Madrid',venue), m[2], m[1], ('Conferencias', title))


def read(c, src, doc):
    if canales.normalized_host(src['url']) != canales.normalized_host(doc[0]):
        return
    if not src.get('own_domain'):
        # Portadas que viven bajo una ruta. No atribuirles el dominio entero.
        page = doc[2]
        if src.get('depth'):
            courses(c, src, doc)
            return
        if not page.title or not src['name'].endswith(' – '+canales.normalized_host(doc[0]).split('.')[0].upper()):
            return
        if plain(page.title) != src['name'].split(' – ')[0]:
            return
    posts(c, src, doc)
    if not src.get('depth'):
        homepage(c, src, doc)
    else:
        courses(c, src, doc)
