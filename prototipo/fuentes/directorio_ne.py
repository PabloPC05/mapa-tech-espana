"""Directorios de escuelas y registros con estado, curso o campos de contacto propios."""
import re

import descubrir
import ciudades
import directorio
import estilos
import operacion
import redes_estudiantiles
import student
from student import plain


# Un registro estudiantil acredita al colectivo aunque este no tenga web propia.
# En los índices mixtos se exige además una señal local en la tarjeta.
OMIT = re.compile(
    r'@|://|ex[ _-]?alumn|alumni|anti(?:cs|guos) (?:alumn|estudiant)|s[eè]niors?|per a majors|'
    r'aula de la experiencia|nau gran|iv ciclo universitario|'
    r'^(?:servi[cz]ios?|serveis?|departament[oa]?|secretar[ií]a|oficina|facultad|escuela|instituto|programa)\b|'
    r'^(?:cor|coro|coral|orfeón?|orquesta|rugby|equipo deportivo)\b|'
    r'\b(?:inactiv[ao]|inactiu|suspendid[ao]|de baja|de baixa|sense activitat)\b', re.I)
INACTIVE = re.compile(r'^(?:(?:estat|estado)\s*:\s*)?(?:inactiv[ao]|inactiu|suspendid[ao]|'
                      r'baixa|baja|de baja|de baixa|sense activitat)[.]?$', re.I)


def fragment(doc, value):
    """Conservar la cita literal sin los contactos de las juntas ni otras filas."""
    if value not in doc[1]:
        raise ValueError('Falta cita literal en el directorio')
    return doc[0], value, None


def roster(src, root, header):
    """Tarjetas, acordeones y filas bajo una cabecera exclusiva del censo."""
    if src.get('notice') and src['notice'] not in plain(root):
        return
    levels = [f'h{i}' for i in range(1, int(header.name[1])+1)]
    sections = [header]
    for label in src.get('sections', []):
        extra = directorio.heading(root, label)
        if extra and extra.name == header.name and plain(extra) == label:
            sections.append(extra)
    for block in root.select(src['entry']):
        # Algunas tarjetas repiten el encabezado para la imagen sin texto.
        titles = [t for t in block.select(src['title']) if plain(t)]
        section = block.find_previous(levels)
        if len(titles) != 1 or not any(section is h for h in sections):
            continue
        title = titles[0]
        if (title.find_parent(['nav', 'aside', 'footer', 'template', 'header']) or
                title.has_attr('hidden') or title.find_parent(hidden=True)):
            continue
        name = plain(title)
        if src.get('include') and not re.search(src['include'], name, re.I):
            continue
        if src.get('exclude') and re.search(src['exclude'], name, re.I):
            continue
        if src.get('required') and not re.search(src['required'], plain(block), re.I):
            continue
        if path := src.get('path'):
            # Las fichas de la universidad no son canales del colectivo.
            url = directorio.target(title, src['url'])
            if not url or not url.startswith('https://'+estilos.host(src['url'])+path):
                continue
        yield name, block, None, section


def registers(layout, root, header):
    """El estado de la fila o del listado prevalece sobre la fecha de inscripción."""
    if layout == 'status':
        table = header.find_next('table', summary='asociaciones')
        if not table or table.find_previous(header.name) is not header or [plain(h) for h in table.select('th')] != [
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
            if state in ('activo', 'activa') or INACTIVE.fullmatch(state):
                yield name, row, None, header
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
                yield plain(fields[0]), notice, None, header
    else:
        today = descubrir.today()
        year = today.year - (today.month < 9)
        title = root.find('h1')
        if not title or not plain(title).endswith(f'{year}-{(year+1)%100:02d}'):
            raise ValueError('Listado fuera del curso actual')
        for section in (header, *header.find_next_siblings('h5')):
            if plain(section) not in (plain(header), 'Agrupacions d’estudiants'):
                break
            index = section.find_next_sibling()
            if not index or 'llista_fons' not in index.get('class', []):
                return
            for a in index.select('li > a[href^="#"]'):
                if root.find(id=a['href'][1:]):
                    yield plain(a), title, None, section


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
            mission = h.parent.select_one('p.missio')
            if h.find_previous(header.name) is not header or not mission or not plain(mission):
                continue
            # El listado también enlaza organizaciones juveniles externas.
            if not re.search(r'\bUPF\b|estudia|pompeu|universi|campus|student|facultat|'
                             r'debat|oratoria|enseñamos|juegos de rol|\bsociety\b', plain(h.parent), re.I):
                continue
            # Mantener el coste de las fichas complementarias. El índice acredita
            # también los grupos sin canal y sin palabras técnicas en su misión.
            detail_link = h.find_parent('a') if re.search(
                r'engineering|ingenier|emprendedor|entrepreneur|consulting|investment|tecnolog|programaci|robot|ciberseg',
                plain(h.parent), re.I) else None
            yield plain(h), h, detail_link
    elif layout == 'profiles':
        for a in root.select('p.bellota > a[href*="/formadesperestudiants/"]'):
            if a.find_previous(header.name) is not header:
                continue
            if re.search(r'game developers|hackerspace|f[oò]rmula student|robòtica', plain(a), re.I):
                yield plain(a), a, a
            elif (len(a.parent.parent.select('p.bellota', limit=2)) == 1
                  and not re.search(r'\bONG\b|no governamental', plain(a.parent.parent), re.I)
                  and re.search(r"estudiants?|estudiantil|estudiantat|student|de l'UJI", plain(a.parent.parent), re.I)):
                yield plain(a), a, None
    elif layout == 'addresses':
        for h in root.select('.wysiwyg > strong'):
            if (h.parent.address and h.find_previous(header.name) is header
                    and re.search(r"estudiants?|estudiantes|\bUdG\b|universitat de girona|erasmus student", plain(h.parent), re.I)
                    and not re.search(r"\brugbi\b|ex-estudiants", plain(h.parent), re.I)):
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
    if layout == 'roster' and src.get('notice'):
        # Algunas portadas de sección sitúan el h1 inmediatamente antes de main.
        header = directorio.heading(soup, src['scope'])
    elif layout == 'course':
        header = next((h for h in root.select('h5') if plain(h) == src['scope']), None)
    else:
        header = directorio.heading(root, src['scope'])
    if (not header or plain(header).casefold() != src['scope'].casefold()
            or (layout == 'roster' and url != src['url'])
            or estilos.host(url) != estilos.host(src['url'])):
        raise ValueError('Ámbito de directorio ausente')
    previous = c.execute("""SELECT count(DISTINCT organization_id) FROM evidence
        WHERE source_url=? AND field_path='name'""", (url,)).fetchone()[0]
    register = layout in ('status', 'recognized', 'course')
    if layout == 'roster':
        rows = roster(src, root, header)
    elif register:
        rows = registers(layout, root, header)
    else:
        rows = ((name, block, link, header) for name, block, link in cards(layout, root, header))
    # El directorio de redes mezcla cuentas institucionales. El censo del
    # consejo acredita las delegaciones sin depender de sus perfiles.
    mixed = layout == 'social' or (layout == 'status' and
                                  'Registro de Asociaciones Universitarias del Consejo de Estudiantes' not in doc[1])
    seen, sites, web_cards = set(), [], []
    addresses = []
    details = 0
    for name, block, a, section in rows:
        key = estilos.norm(name)
        if (not key or key in seen or not 2 <= len(name) <= 170 or
                OMIT.search(name) or block.has_attr('hidden')
                or block.find_parent(['nav', 'aside', 'footer', 'template']) or block.find_parent(hidden=True)
                or block.find_parent('form') is not header.find_parent('form')):
            continue
        if mixed and directorio.OFFTOPIC.search(name) and not directorio.TECHNICAL.search(name):
            continue
        # Una baja explícita cuenta para la integridad del listado. Incluso
        # si cesan todas las asociaciones, no se confunde con un HTML vacío.
        seen.add(key)
        state_fields = ([plain(block.find_all('td', recursive=False)[4])] if layout == 'status'
                        else block.stripped_strings)
        if any(INACTIVE.fullmatch(t) for t in state_fields):
            directorio.withdraw(c, url, name)
            continue
        quote = plain(block) if layout == 'centres' else name
        contacts = [] if register or a or layout == 'roster' else list(fields(layout, block, url, name))
        if layout == 'students':
            # Hay fichas que repiten la cuenta de otra asociación junto a la propia.
            own = [target for _,target in contacts if directorio.kind(target)=='instagram'
                   and estilos.norm(name)==estilos.norm(target.rstrip('/').split('/')[-1])]
            if own:
                contacts = [(a,t) for a,t in contacts if directorio.kind(t)!='instagram' or t in own]
        site = next((target for _, target in contacts if directorio.kind(target) == 'website'), None)
        follow = (layout == 'roster' and section is header and src.get('enrich')
                  and re.search(src['enrich'], plain(block), re.I))
        if src.get('web_cards') or follow:
            site = next((u for k, u, _ in directorio.linked(block, url, name, 'card') if k == 'website'), None)
        uni, city = src['university'], src.get('city')
        scope = src.get('notice') or plain(section)
        kind = src.get('section_kinds', {}).get(scope, src['kind'])
        domain = redes_estudiantiles.team_domain(block) if layout=='addresses' else None
        ident = directorio.identity(c, name, student.university(c, uni), student.town(c, city), site,
                                    student.key(kind, uni, key), team_domain=domain)
        student.organization(c, fragment(doc, quote), name, kind, quote, uni, city, ident=ident)
        redes_estudiantiles.prove_domain(c,ident,url,domain)
        if not city:
            ciudades.scope(c,ident,uni,scope)
            if layout=='students' or src.get('entry') in ('.collapse-container','.ap-section.udc-user-content'):
                ciudades.mentioned(c,ident,url,uni,plain(block))
            if layout=='addresses' and len(block.find_all('address'))==1:
                ciudades.postal(c,ident,uni,url,plain(block.address))
            elif layout=='campus' and soup.title:
                title=plain(soup.title)
                if title.startswith(scope+' | ') and ' | Campus ' in title:
                    campus=title.split(' | Campus ')[-1]
                    if campus and re.search(r'\b\d{5} '+re.escape(campus)+r'\b',doc[1]):
                        ciudades.assign(c,ident,campus,fragment(doc,title),title)
        student.proof(c, 'organization', ident, fragment(doc, scope), 'scope', scope, scope)
        if layout == 'roster':
            if src.get('addressLink') and (link:=block.select_one(src['addressLink'])):
                dest = directorio.target(link,url)
                if (dest and dest.startswith('https://'+estilos.host(url)+src['path']) and plain(link)==name
                        and c.execute("SELECT 1 FROM organizations WHERE id=? AND municipality_id IS NULL",(ident,)).fetchone()):
                    addresses.append((ident,name,dest))
            if site or follow:
                web_cards.append((ident, name, block))
            continue
        if register:
            state = plain(block)
            student.proof(c, 'organization', ident, fragment(doc, state), 'directory_status', state, state)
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
    if len(seen) < (2 if layout == 'roster' else 1) or len(seen)*2 < previous:
        raise ValueError('Índice sin organizaciones reconocibles o incompleto')
    if addresses:
        key = 'sedes:'+url
        cursor = operacion.get(c,key).get('last','')
        addresses.sort(key=lambda row:(row[2]<=cursor,row[2]))
        for ident,name,dest in addresses[:4]:
            ciudades.declared(c,ident,name,dest)
            operacion.store(c,key,{'last':dest})
    # Una ficha local de una federación no acredita las redes del pie internacional.
    directorio.enrich(c, doc, web_cards, official=sites, follow=layout != 'missions')
