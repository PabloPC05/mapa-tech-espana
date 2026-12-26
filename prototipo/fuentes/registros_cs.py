"""Registros universitarios completos. La pertenencia no exige tener web propia."""
import re

import ciudades
import directorio as dr
import estilos
import student
from student import plain

INVALID = re.compile(
    r'@|://|\b(?:inactiv[ao]s?|extint[ao]s?|disuelt[ao]s?|alumni|exalumnos|egresados|'
    r'patrocinadores|servicios|secretaría|contacto|normativa|reglamento|solicitudes|'
    r'graduaciones|oficina|vicerrectorado|coro|rugby|GDG|IEEE|BEST|EUROAVIA)\b|'
    r'antiguos alumnos|sin actividad|no activ[ao]|club deportivo|google developer|^asociación coral\b|'
    r'^(?:facultad|escuela|universidad|departamento|equipo rectoral|servicio|enlaces|información)\b', re.I)


INACTIVE = re.compile(r'\b(?:inactiv[ao]s?|sin actividad|disuelt[ao]s?|inactive|no longer active)\b', re.I)


def within(node, header):
    if node.find_previous(header.name) is not header or node.has_attr('hidden'):
        return False
    # La cuadrícula general de Burgos tiene una barra lateral. Solo interesa
    # la columna de la noticia. En Granada los títulos llevan la clase topmenu.
    column = node.find_parent(class_='inner-content__col')
    if column and not any(parent is column for parent in header.parents):
        return False
    return not dr.excluded(node.parent if 'topmenu' in node.get('class', []) else node, column)


def panels(root):
    # Dos directorios de escuela ya identifican Industriales y parte de Navales.
    for panel in root.select('#central .panel > ol > [role=tabpanel][id]'):
        school = panel.parent.parent.find('h1', recursive=False)
        prev = panel.find_previous_sibling()
        if not school or not prev or prev.get('role') != 'tab' or dr.excluded(panel):
            continue
        label = prev.find('a', attrs={'aria-controls': panel['id']}, href='#'+panel['id'])
        if not label or dr.excluded(label):
            continue
        centre, name, body = plain(school), plain(label), plain(panel)
        if centre == 'ETSI INDUSTRIALES' or not centre.startswith(('ETS', 'EUIT', 'FAC.')):
            continue
        if centre == 'ETSI NAVALES' and re.search('informatica|modelismo', name, re.I):
            continue
        if name == 'EURIELEC':  # Rama de EESTEC acreditada por la red.
            continue
        if ('Centro: '+centre not in body or not body.startswith('Actividad: ')
                or not re.search(r'Presentación: \S.{10,}? Centro:', body)
                or re.match(r'Actividad: (?:Club Deportivo|Deportiva)', body, re.I)
                or INACTIVE.search(body)):
            continue
        yield name, centre, None, body.split(' Presentación:')[0]


def clubs(root, header):
    # En la misma lista de CampusGroups hay graduaciones y servicios. La
    # categoría debe figurar en cada tarjeta y el contador en la lista completa.
    titles = root.select('form#form_clubs ul.list-group > li.list-group-item .media-body > h2.media-heading')
    counts = [int(m[1]) for a in root.select('a[href]') if
              (m := re.fullmatch(r'IE Student Clubs (\d+)', plain(a)))]
    if counts != [len(titles)]:
        raise ValueError('Directorio de clubes parcial')
    def base(name):
        return re.sub(r' (?:MIX|SC|MC)$', '', name, flags=re.I)
    campuses = {}
    for title in titles:
        name = plain(title)
        campuses.setdefault(estilos.norm(base(name)),set()).add(name)
    for title in titles:
        category = title.find_next_sibling('p')
        link = title.find('a', href=True)
        if not category or not link or title.find_previous('h1') is not header:
            continue
        label, name = plain(category), plain(title)
        body = plain(title.parent)
        activity = re.search(r'Event organized - x[1-9]\d*\b', body)
        if (not label.startswith('IE Student Clubs - ') or re.search('Institutional|Sports &', label)
                or not re.search(r'\b(?:Club|Society|Student Committee|Student Government|Consulting|ELSA)\b', name)
                or not activity or INACTIVE.search(body) or title.has_attr('hidden')
                or title.find_parent(['aside','nav','footer','template']) or title.find_parent(hidden=True)):
            continue
        # El sufijo de campus solo ubica al club si es su única ficha.
        city = None
        if len(campuses[estilos.norm(base(name))])==1:
            city = {'SC':'Segovia','MC':'Madrid'}.get(name.split()[-1])
        yield base(name), label, city, activity[0]


def entries(src, root, header):
    layout = src['registry']
    if layout == 'panels':
        yield from panels(root)
    elif layout == 'clubs':
        yield from clubs(root, header)
    elif layout == 'tabs':
        for tab in root.select('ul#pestanas > li.pestana[id]'):
            anchor = tab.find('a', href='#'+tab['id'], recursive=False)
            if not anchor or not within(tab, header):
                continue
            campus = plain(anchor)
            city = {'Getafe':'Getafe', 'Leganés':'Leganés', 'Colmenarejo':'Colmenarejo',
                    'Puerta de Toledo':'Madrid'}.get(campus)
            if not city:
                continue
            for title in tab.select('.contenidoPestana .desplegable > .marcoParrafo > h2'):
                block = title.find_parent(class_='marcoLiso')
                if (block and within(title, header) and block.find('p')
                        and not INACTIVE.search(plain(block))):
                    yield plain(title), campus, city, None
    elif layout == 'accounts':
        for a in root.select('.accordion-body-contents a[href^="mailto:"]'):
            if not within(a, header) or not re.fullmatch(
                    r'mailto:[\w.\-]+\.asociacion(?:\.\w+)?@uam\.es', a['href'], re.I):
                continue
            # La EPS ya mantiene su propio índice, con las siglas desarrolladas.
            section = a.find_parent(class_='accordion-item')
            label = section.select_one('.accordion-header') if section else None
            line = a.find_parent(['dt','dd','p'])
            title = line.find_previous_sibling() if line else None
            if (not title or title.name not in ('dt','p') or title.a or not label
                    or plain(label) == 'Escuela Politécnica Superior' or a['href'].startswith('mailto:crm.')):
                continue
            yield plain(title), plain(label), None, None
    elif layout == 'cells':
        # En Industriales el nombre bajo el logo también es literal cuando
        # no hay enlace. Las dos filas tienen que corresponderse por columna.
        for row in root.select('tr'):
            above = row.find_previous_sibling('tr')
            if not above or not within(row, header):
                continue
            cells = row.find_all('td', recursive=False)
            logos = above.find_all('td', recursive=False)
            if len(cells) < 2 or len(cells) != len(logos):
                continue
            for cell, logo in zip(cells, logos):
                name = plain(cell)
                if (logo.img and logo.img.get('alt','').casefold() == name.casefold()
                        and not re.search(r'extern[ao]', name, re.I)):
                    yield name, plain(header), src.get('city'), None
    elif layout == 'lines':
        listing = header.find_next('ul')
        if listing and within(listing, header):
            for item in listing.find_all('li', recursive=False):
                if not item.contents or not isinstance(item.contents[0], str) or dr.excluded(item):
                    continue
                line = item.contents[0].strip()
                if re.search(r'\basociación\b|equipo de formula student', line, re.I) and not INACTIVE.search(plain(item)):
                    yield line.split(':')[0], plain(header), src.get('city'), None
    elif layout == 'studentBodies':
        for title in root.select(src['selector']):
            if not within(title, header):
                continue
            desc = title.find_next('p')
            if (desc and desc.find_previous(title.name) is title
                    and re.search(r'delegación de estudiantes|grupo de estudiantes|asociaciones de estudiantes', plain(desc), re.I)):
                yield plain(title), plain(header), None, plain(desc).split('.')[0]
    elif layout == 'titles':
        for title in root.select(src['selector']):
            if not within(title, header):
                continue
            name = plain(title).removeprefix('📚. ')
            if src.get('prefix') and not re.match(src['prefix'], name, re.I):
                continue
            evidence = None
            if src.get('numbered'):
                body = plain(title.parent)
                if INACTIVE.search(body) or not re.search(r'Código en el registro de asociaciones\s*:\s*\d+', body):
                    continue
                evidence = body
                # Estas dos siglas son ya las claves del directorio de Ciencias.
                if re.search(r'Siglas\s*:\s*(?:AEBI|AMAT)\b', body):
                    continue
            city = src.get('city')
            if src.get('webIndex') == 'headings' and title.parent.get('itemprop') == 'articleBody':
                fields = []
                for item in title.find_next_siblings():
                    if dr.HEAD.match(item.name):
                        break
                    if item.name == 'p':
                        fields.append(plain(item))
                if not fields or INACTIVE.search(' '.join(fields)):
                    continue
                if not any(city and city in f and f.startswith(('Localización:', 'Ubicación:')) for f in fields):
                    city = None
            yield name, plain(header), city, evidence


def ingest(c, src, doc, header, known):
    url, text, soup = doc
    if not header or plain(header).casefold() != src['scope'].casefold() or dr.canonical(url) != dr.canonical(src['url']):
        raise ValueError('Registro sin ámbito acreditado')
    rows = {}
    for name, scope, city, evidence in entries(src, soup.main or soup, header):
        if (not 2 <= len(name) <= 170 or (INVALID.search(name) and not (name == 'BEST' and name in known))
                or INACTIVE.search(scope)
                or name not in text or not scope or scope not in text or (evidence and evidence not in text)):
            continue
        rows.setdefault(estilos.norm(name), (name, scope, city, evidence))
    if len(rows) < 2:
        raise ValueError('Registro sin fichas repetidas')
    # Un enlace no puede reactivar una fila descartada por su estado.
    linked = []
    for name, scope, city, evidence in rows.values():
        if name in known:
            linked.append((name, known[name]))
            continue
        # Conservar sólo los fragmentos literales necesarios, sin las listas de
        # directivos ni los contactos que acompañan a los nombres.
        kind = src['kind']
        if src['registry'] == 'studentBodies' and 'Delegación de Estudiantes' in evidence:
            kind = 'Delegación de estudiantes'
        ident = student.organization(c, (url,name,None), name, kind, name, src['university'], city)
        student.proof(c, 'organization', ident, (url,scope,None), 'scope', scope, scope)
        if src['registry']=='clubs' and city:
            title = name+(' SC' if city=='Segovia' else ' MC')
            student.proof(c,'organization',ident,(url,title,None),'city',city,title)
        elif not city:
            ciudades.scope(c,ident,src['university'],scope)
        if evidence:
            student.proof(c, 'organization', ident, (url,evidence,None), 'directory_status', evidence, evidence)
    return len(rows)-len(linked), linked
