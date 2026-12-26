"""Directorios de escuelas y registros con estado, curso o campos de contacto propios."""
import re

import descubrir
import directorio
import estilos
import student
from student import plain


def registers(c, layout, doc, root, header):
    """El estado de la fila o del listado prevalece sobre la fecha de inscripción."""
    if layout == 'status':
        table = header.find_next('table', summary='asociaciones')
        if not table or [plain(h) for h in table.select('th')] != [
                'ORDEN', 'NOMBRE', 'FECHA DE INSCRIPCIÓN', 'Nº DE REGISTRO', 'ESTADO']:
            return
        states = {}
        for row in table.select('tr'):
            fields = row.find_all('td', recursive=False)
            if len(fields) != 5:
                continue
            name, state = plain(fields[1]), plain(fields[4]).lower()
            if name in states and states[name][0] != state:
                raise ValueError('Estados contradictorios en el registro')
            states[name] = state, row
        for name, (state, row) in states.items():
            if state in ('activo', 'activa'):
                yield name, row
            elif state in ('suspendida', 'suspendido', 'baja'):
                directorio.withdraw(c, doc[0], name)
    elif layout == 'recognized':
        notice = header.find_next_sibling('p')
        if not notice or plain(notice) != "Associacions d'estudiants en actiu reconegudes per la UIB:":
            return
        table = notice.find_next_sibling('table')
        if not table or [plain(h) for h in table.select('th')] != ['Associació', 'Adreça electrònica']:
            return
        for row in table.select('tbody tr'):
            fields = row.find_all('td', recursive=False)
            if len(fields) == 2 and '@' in plain(fields[1]):
                yield plain(fields[0]), notice
    else:
        today = descubrir.today()
        year = today.year - (today.month < 9)
        title = root.find('h1')
        if not title or not plain(title).endswith(f'{year}-{(year+1)%100:02d}'):
            raise ValueError('Listado fuera del curso actual')
        index = header.find_next_sibling()
        if not index or 'llista_fons' not in index.get('class', []):
            return
        for a in index.select('li > a[href^="#"]'):
            if root.find(id=a['href'][1:]):
                yield plain(a), title


def cards(layout, root, header):
    """Solo títulos del componente de estudiantes. No convertir la ficha en su web."""
    if layout == 'students':
        for block in root.select('article .libros'):
            title = block.select_one('p > strong')
            if title and re.search(r'formula student|cohetería|maker club|desarrollo de software|'
                                   r'asociación|organización sin ánimo de lucro|formado por estudiantes',
                                   plain(block), re.I):
                yield plain(title), block, None
    elif layout == 'social':
        table = header.find_next('table')
        if (not table or table.find_previous('h2') is not header or
                [plain(h).strip(' \u200b') for h in table.select('th')] != ['Nombre', 'Twitter', 'Facebook', 'Instagram']):
            return
        for row in table.select('tr'):
            fields = row.find_all('td', recursive=False)
            if len(fields) != 4 or not row.select_one('a[href]'):
                continue
            name = plain(fields[0]).strip(' \u200b')
            if (re.match(r'^(Consejo|Delegación) de (alumnos|Estudiantes)\b', name, re.I)
                    and 'Industriales y Telecomunicación' not in name):
                yield name, fields[3], None
    elif layout == 'faculty':
        for block in root.select('section.information-detail__body__section'):
            if block.h2 and 'Asociación de estudiantes de ' in plain(block):
                yield plain(block.h2), block, None
    elif layout == 'clubs':
        for block in root.select('[data-analytics-asset-title="BANNER_CLUBS_CODIGO"] .card-overlay-foto'):
            if block.h4 and re.search(r'\bCLUB\b|RACING', plain(block.h4), re.I):
                yield plain(block.h4), block, None
    elif layout == 'columns':
        for block in root.select('article .et_pb_column'):
            if block.h2 and block.select_one('a[href*="instagram.com/"]') and len(block.select('h2')) == 1:
                yield plain(block.h2), block, None
    elif layout == 'accordion':
        panel = header.find_next_sibling()
        if not panel or not header.get('id') or panel.get('aria-labelledby') != header['id']:
            return
        for h in panel.select('p > strong'):
            links = h.parent.find_next_sibling()
            if links and links.name == 'ul' and links.select_one('a[href]'):
                yield plain(h), links, None
    elif layout == 'inspire':
        for h in header.parent.select('.card-body > h4'):
            a = h.parent.find('a', href=True)
            if a and plain(a) == 'Coneix '+plain(h)+' →':
                yield plain(h), h, a
    elif layout == 'missions':
        # El índice supera el cupo de fichas. Acotar por título y misión explícita.
        for h in root.select('.noticia a[href] .caixa_assoc > h3.assoc'):
            if re.search(r'engineering|ingenier|emprendedor|entrepreneur|consulting|investment|'
                         r'life science|\bESG\b|tecnolog|programaci|robot|ciberseg', plain(h.parent), re.I):
                yield plain(h), h, h.find_parent('a')
    elif layout == 'profiles':
        for a in root.select('p.bellota > a[href*="/formadesperestudiants/"]'):
            if re.search(r'game developers|hackerspace|f[oò]rmula student|robòtica', plain(a), re.I):
                yield plain(a), a, a
    elif layout == 'addresses':
        for h in root.select('.wysiwyg > strong'):
            if re.search(r"Associació d['’]Estudiants d|Racing Team", plain(h), re.I) and h.parent.address:
                yield plain(h), h.parent, None
    elif layout == 'cards':
        for block in root.select('.uoc-card__top'):
            if (block.h3 and block.h3.find_previous('h2') is header and
                    (label := block.select_one('.uoc-card__pretitle')) and plain(label) == 'Associació'
                    and not re.search(r'Google Developer|\bGDG\b', plain(block.h3), re.I)):
                yield plain(block.h3), block, None
    elif layout == 'campus':
        for a in root.select('article .views-field-title a[href]'):
            if re.search(r'Algorítmica|Robótica|videojuegos|Technova|Consejo de Estudiantes', plain(a), re.I):
                yield plain(a), a, None
    elif layout == 'teams':
        for a in root.select('h3 > a.u-link[href]'):
            title = a.parent
            if (re.search(r'robótica|autosport|formula student', plain(title), re.I)
                    and {n['href'] for n in title.select('a[href]')} == {a['href']}):
                yield plain(title), title, a
    elif layout == 'tabs':
        for button in root.select('.ant-tabs-tabpane-active button.ant-btn-modal'):
            if re.search(r'Astrofísica|Laboratorio de diseño|Bolsa|tecnología|robótica', plain(button), re.I):
                yield plain(button), button, None
    elif layout == 'centres' and 'las Delegaciones de Centro' in plain(header.parent):
        for block in root.select('.team-grid .card'):
            a = block.find('a', href=True)
            # EPSE ya tiene ficha completa vía CEET.
            if block.h3 and a and plain(a) == 'Ver Delegación' and 'EPSE' not in plain(block.h3):
                yield 'Delegación de Centro · '+plain(block.h3), block.h3, None


def fields(layout, block, base, name):
    """Campos del colectivo que los lectores generales no reconocen."""
    for a in block.select('a[href]'):
        if (a.find_parent(['footer', 'aside', 'nav']) or
                a.find_parent('form') is not block.find_parent('form')):
            continue
        url = directorio.target(a, base)
        if not url:
            continue
        platform = directorio.kind(url)
        label = plain(a)
        if layout == 'missions' and (
                estilos.host(url).removeprefix('www.') in ('aiesec.org', 'synapse-connect.org')
                or url.rstrip('/').endswith('/aiesecspain')):
            continue  # Directorio mundial o nacional, no la sede de Barcelona.
        if platform == 'website':
            if (layout == 'students' and label.lower().startswith('web: ')
                    and label[5:] == estilos.host(url)):
                yield a, url
            elif (layout == 'faculty' and plain(a.parent).startswith('Acceso a su página web : ')
                  and name.lower() in url.lower()):
                yield a, url
            elif (layout == 'clubs' and a.get('title') and estilos.norm(a['title']) == estilos.norm(name)
                  and 'racing' in name.lower()):
                yield a, url
            elif layout == 'cards' and label == "Web de l'associació":
                yield a, url
            elif layout == 'missions' and label == 'Sitio web' and a.parent.select_one('.fa-globe'):
                yield a, url
            elif layout == 'inspire' and label in ('Web oficial', 'Official website'):
                yield a, url
            elif layout == 'profiles' and plain(a.parent).startswith('Web: ') and label.rstrip('/') == url.rstrip('/'):
                yield a, url
            elif layout == 'addresses' and 'RACING TEAM' in name and label == url:
                yield a, url
        elif platform in ('instagram', 'github'):
            if ((layout == 'social' and platform == 'instagram' and label.strip(' \u200b') == '@'+url.rstrip('/').split('/')[-1])
                    or (layout == 'students' and platform == 'instagram' and re.match(r'Instr?agram: @', label, re.I)
                        and label.split('@')[-1] == url.rstrip('/').split('/')[-1])
                    or (layout in ('cards', 'accordion', 'inspire') and label.lower() == platform)
                    or (layout == 'columns' and label == 'Seguir' and estilos.norm(name) in estilos.norm(url))
                    or (layout == 'missions' and platform == 'instagram' and a.find_parent(class_='xarxes')
                        and a.select_one('img[alt="Instagram"]'))
                    or (layout == 'profiles' and plain(a.parent).lower().startswith(platform+':'))
                    or (layout == 'teams' and label.lower().startswith(platform+': @'))):
                yield a, url


def detail(c, ident, layout, name, url, a):
    dest = directorio.target(a, url)
    if not dest or estilos.host(dest) != estilos.host(url):
        return
    try:
        final, _, soup = student.document(dest)
    except Exception as exc:
        student.hold(c, 'organization', dest, 'channel_unavailable',
                     {'organization': ident, 'error': type(exc).__name__})
        return
    block = soup.select_one({'profiles': '.uji-editor', 'inspire': 'main',
                             'missions': '.noticia-maximized', 'teams': 'main'}[layout])
    if layout == 'teams':
        title = soup.title
    elif layout == 'profiles':
        title = soup.select_one('main h2')
    else:
        title = block and block.h1
    if (not block or not title or estilos.host(final) != estilos.host(url)
            or estilos.norm(plain(title).split(' | ')[0]) != estilos.norm(name)):
        student.hold(c, 'organization', dest, 'directory_mismatch', {'organization': ident})
        return
    student.proof(c, 'organization', ident, (url, str(a), 'a[href]'), 'detail', dest, str(a))
    return block, final


def ingest(c, src, doc):
    url, _, soup = doc
    root = soup.find('main') or soup
    layout = src['northeast']
    if layout == 'course':
        header = next((h for h in root.select('h5') if plain(h) == src['scope']), None)
    else:
        header = directorio.heading(root, src['scope'])
    if (not header or plain(header).casefold() != src['scope'].casefold()
            or estilos.host(url) != estilos.host(src['url'])):
        raise ValueError('Ámbito de directorio ausente')
    previous = c.execute("""SELECT count(DISTINCT organization_id) FROM evidence
        WHERE source_url=? AND field_path='name'""", (url,)).fetchone()[0]
    register = layout in ('status', 'recognized', 'course')
    if register:
        rows = ((name, block, None) for name, block in registers(c, layout, doc, root, header))
    else:
        rows = cards(layout, root, header)
    seen, sites = set(), []
    details = 0
    for name, block, a in rows:
        key = estilos.norm(name)
        if (not key or key in seen or not 2 <= len(name) <= 170 or
                re.search(r'@|://|exalumn|alumni|s[eè]niors?|per a majors|\btuna\b|\binactiv[ao]\b', name, re.I)
                or block.find_parent(['nav', 'aside', 'footer', 'template']) or block.find_parent(hidden=True)
                or block.find_parent('form') is not header.find_parent('form')):
            continue
        seen.add(key)
        if layout != 'students' and directorio.OFFTOPIC.search(name) and not directorio.TECHNICAL.search(name):
            continue
        quote = plain(block) if layout == 'centres' else name
        contacts = [] if register or a else list(fields(layout, block, url, name))
        site = next((target for _, target in contacts if directorio.kind(target) == 'website'), None)
        uni, city = src['university'], src.get('city')
        ident = directorio.identity(c, name, student.university(c, uni), student.town(c, city), site,
                                    student.key(src['kind'], uni, key))
        student.organization(c, doc, name, src['kind'], quote, uni, city, ident=ident)
        student.proof(c, 'organization', ident, doc, 'scope', plain(header), plain(header))
        if register:
            student.proof(c, 'organization', ident, doc, 'directory_status', plain(block), plain(block))
            continue
        if c.execute('SELECT status FROM organizations WHERE id=?', (ident,)).fetchone()[0] != 'active':
            continue
        base = url
        if a:
            if details >= 16:
                student.hold(c, 'organization', url, 'directory_limit', {'organization': ident})
                continue
            details += 1
            entry = detail(c, ident, layout, name, url, a)
            if not entry:
                continue
            block, base = entry
            contacts = fields(layout, block, base, name)
        for anchor, target in contacts:
            if directorio.kind(target) == 'website':
                sites.append((ident, target, name, anchor, base))
            else:
                directorio.attest(c, ident, target, base, anchor)
    if not seen or len(seen)*2 < previous:
        raise ValueError('Índice sin organizaciones reconocibles o incompleto')
    # Una ficha local de una federación no acredita las redes del pie internacional.
    directorio.enrich(c, doc, [], official=sites, follow=layout != 'missions')
