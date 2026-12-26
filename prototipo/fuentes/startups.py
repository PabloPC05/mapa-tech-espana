"""Prueba del origen de proyectos. Las citas y las propuestas se quedan en SQLite."""
from email.utils import parsedate_to_datetime
from hashlib import sha256
from urllib.parse import urldefrag
import json
import re

from defusedxml import ElementTree
import descubrir, ediciones, estilos, revision, student


# Un dominio permite leer una noticia, pero no acredita ninguna universidad o programa.
SITES = {
    'www.upc.edu': 'UPC', 'rdi.upc.edu': 'UPC',
    'www.upv.es': 'UPV', 'www.upm.es': 'UPM', 'www.etsit.upm.es': 'UPM',
    'www.ucm.es': 'UCM', 'tribuna.ucm.es': 'UCM',
}
UNIVERSITIES = {
    'UPC': 'Universitat Politècnica de Catalunya',
    'UPV': 'Universitat Politècnica de València',
    'UPM': 'Universidad Politécnica de Madrid',
    'UCM': 'Universidad Complutense de Madrid',
}
PROGRAMS = {'UPC': r'Emprèn UPC', 'UPV': r'IDEAS UPV|StartUPV', 'UPM': r'(?i:actúaUPM)',
            'UCM': r'Compluemprende|(?i:Dream ?BIG UCM)|iGEM'}
PROGRAM = '|'.join(PROGRAMS.values())
NAME = r"[A-ZÁÉÍÓÚÑ0-9][\w-]{1,39}(?: [A-ZÁÉÍÓÚÑ0-9][\w-]{1,30}){0,2}"
PERSON = r"(?:estudiantes?|alumn[oa]s?|graduad[oa]s?)"
CAMPUS = '|'.join([*UNIVERSITIES, *UNIVERSITIES.values()])
# Gramática cerrada. Ni el resto del párrafo ni un segundo sujeto pueden completar el vínculo.
DIRECT = re.compile(
    rf"^(?:[Ee]l |[Ll]a )?['‘’]?(?P<stage>proyecto|start-?up|empresa|proyecto pre-seed)['‘’]? "
    rf"(?P<name>{NAME}) ?,? (?:fue |ha sido )?(?:fundad[oa]|cread[oa]|idead[oa]) por "
    rf"(?:(?:un[ao]?|dos|tres|cuatro|cinco|seis|siete|ocho|nueve|diez|\d{{1,2}}) )?(?P<who>{PERSON}) "
    r"de (?:la )?(?:(?:Escuela|Facultad|ETSI) (?:[A-ZÁÉÍÓÚÑ][\w()-]*,? |\([A-Z]+\) |de |y ){1,16}de la )?"
    rf"(?P<uni>{CAMPUS}) "
    r"(?:(?P<months>\d{1,2}) meses? (?:antes de la fundación|antes de crear el proyecto) )?"
    rf"(?:en el marco del |dentro del |en (?:el )?)(?:programa )?(?P<program>{PROGRAM})(?=\s*[,.;]|$)"
)
MASTER = re.compile(
    rf"^(?P<name>{NAME}) ?, el proyecto de [a-záéíóúñ ]{{3,65}} ideado y realizado por "
    r"[\w -]{2,100} ?, estudiantes del (?P<program>(?:Máster Universitario|Grado) en "
    rf"[\w ,-]{{3,100}}?) de la (?P<uni>{CAMPUS})\b"
)
JOINT = re.compile(
    r"^(?:\d{2}\.\d{2}\.\d{4} )?[A-ZÁÉÍÓÚÑ][\w-]+(?: [A-ZÁÉÍÓÚÑ][\w-]+){1,4} y "
    r"[A-ZÁÉÍÓÚÑ][\w-]+(?: [A-ZÁÉÍÓÚÑ][\w-]+){1,4} son estudiantes de la (?:ETSI|Escuela|Facultad) de [\w ]{2,65} (?P<uni>UPM)\. "
    rf"Ambos han fundado (?P<name>{NAME})\. Con este proyecto empresarial se presentaron a "
    rf"(?:la pasada edición de )?la competición (?P<program>{PROGRAM})\."
)
TEAM = re.compile(rf"^(?P<name>{NAME}) ?, (?:el |un )?proyecto de estudiantes de la (?P<uni>{CAMPUS}) ?, "
                  rf"(?:que )?(?:aspira a triunfar|participa|compite) en el (?P<program>{PROGRAM})$")


def project(name, university=None, program=None, stage=None, basis=None, citation=None):
    row = {'name': name, 'quotes': {'name': name}}
    for field, value in [('university', university), ('program', program), ('stage', stage), ('eligibility', basis)]:
        if value:
            row[field] = value
            row['quotes'][field] = citation
    return row


def extract(blocks, site):
    """Cada coincidencia completa una ficha por sí sola. Cruces de párrafos solo por nombre."""
    for text in blocks:
        match = DIRECT.match(text) or MASTER.match(text) or JOINT.match(text)
        if match and match['uni'] in (site, UNIVERSITIES[site]):
            if match.re != MASTER and not re.fullmatch(PROGRAMS[site], match['program']):
                continue
            name, clause = match['name'], match[0]
            stage = {'proyecto': 'proyecto', 'proyecto pre-seed': 'pre-seed'}.get(match.groupdict().get('stage', 'proyecto'))
            row = project(name, UNIVERSITIES[site], match['program'], stage, 'student', clause)
            if match.re == DIRECT:
                who = match['who']
                if who.startswith('graduad'):
                    if not match['months']:
                        del row['eligibility'], row['quotes']['eligibility']
                    elif int(match['months']) > 24:
                        continue
                    else:
                        row['eligibility'] = 'recent_graduate'
                elif match['months']:
                    continue
            if match.re == JOINT:
                for field in ('eligibility', 'stage', 'program', 'university'):
                    row['quotes'][field] = clause[clause.index('son estudiantes'):]
                # Presentarse a un premio no prueba el desarrollo en el programa.
                prototype = re.compile(r'\b' + re.escape(name) +
                                       r'\b(?:[^.]{1,120}\. ){1,2}[^.]{0,80}(?:durante|a lo largo de) la competición '
                                       r'[^.]{0,65}(?:prototipo|modelo de negocio)\b')
                if progress := next((m for part in blocks if (m := prototype.search(part))), None):
                    row['development'] = row['program']
                    row['quotes']['development'] = progress[0]
                else:
                    del row['program'], row['quotes']['program']
                incorporated = re.compile(r'\b' + re.escape(name) + r' era una idea [a-záéíóúñ ]{1,40} y a día de hoy somos una empresa ya constituida\b')
                if proof := next((m for part in blocks if (m := incorporated.search(part))), None):
                    row['stage'] = 'constituida'
                    row['quotes']['stage'] = proof[0]
            yield row
            continue
        title = TEAM.fullmatch(text)
        if title and title['uni'] in (site, UNIVERSITIES[site]) and re.fullmatch(PROGRAMS[site], title['program']):
            name = title['name']
            start = re.compile(r'estudiantes de la Facultad de [\w ]{3,60} ?, fueron (?:las|los) que iniciaron la iniciativa '
                               + re.escape(name) + r'\b')
            row = project(name, UNIVERSITIES[site], title['program'], 'proyecto', citation=text)
            phase = re.compile(r'(?:primera fase|inicio) del ' + re.escape(title['program']) +
                               r',? (?:que )?consiste en (?:formar|crear) un equipo en la universidad')
            if formation := next((m for part in blocks if (m := phase.search(part))), None):
                row['development'] = row['program']
                row['quotes']['development'] = formation[0]
            else:
                del row['program'], row['quotes']['program']
            if founding := next((m for part in blocks if (m := start.search(part))), None):
                row['eligibility'] = 'student'
                row['quotes']['eligibility'] = founding[0]
            yield row
            continue
        yield from partial(text, site)


def partial(text, site):
    """Indicios privados. Un premio o una propuesta no demuestran quién la creó."""
    if m := re.match(rf"^({NAME}) es un proyecto nacido en la ({UNIVERSITIES[site]})"
                     rf"(?:, donde ({PROGRAM}) ha sido clave para su desarrollo)?", text):
        yield project(m[1], m[2], m[3], 'proyecto', citation=m[0])
    elif m := re.match(rf"^({NAME}), proyecto impulsado desde la ({site})\b", text):
        yield project(m[1], UNIVERSITIES[site], stage='proyecto', citation=m[0])
    elif m := re.search(rf"\b(?:co)?fundadores de ({NAME}) ?, [^.]*?con su proyecto\b", text):
        yield project(m[1], stage='proyecto', citation=m[0])
    elif m := re.match(rf"Premio (?:Proyecto )?[Ee]studiantes(?: \([^)]+\))?: ({NAME})(?:\.|$| Con el nombre)", text):
        yield project(m[1]) | {'context': m[0]}
    elif m := re.search(rf"\bestudiante(?:s)? del [^.;:]{{2,205}}? (?:con su proyecto|con su propuesta) ({NAME})(?=\s*[,.;]|$| en la )", text):
        uni = UNIVERSITIES[site] if UNIVERSITIES[site] in m[0] else None
        yield project(m[1], uni, stage='proyecto' if 'su proyecto' in m[0] else None, citation=m[0]) | {'context': m[0]}
    elif site == 'UCM' and (m := re.match(r"El proyecto Complutense (\w{3,40}) alcanza la medalla .{1,95}?\((iGEM)\)", text)):
        yield project(m[1], UNIVERSITIES[site], m[2], 'proyecto', citation=m[0])
    elif m := re.match(rf"^({NAME}) está compuesta por un gran número de estudiantes:", text):
        yield project(m[1]) | {'context': m[0]}
    elif m := re.match(rf"^(?:[Ll]a |[Ee]l )?(?:start-?up|empresa|proyecto) ({NAME}) ?,? "
                       r"(?:fue )?(?:fundad[oa]|cread[oa]|idead[oa]) por [^.;]{0,150}?(?:estudiantes?|graduad[oa]s?)\b", text):
        yield project(m[1], stage='proyecto' if 'proyecto' in m[0] else None, citation=m[0]) | {'context': text[:300]}


def results(doc):
    """Tarjetas de la edición pasada. La convocatoria actual no acredita a esos equipos."""
    url, _, soup = doc
    if estilos.host(url) != 'hackudc.com':
        return
    for card in soup.select('article'):
        link = card.select_one('a[href^="https://devpost.com/software/"]')
        heading = card.find_previous('h2')
        if not link or not heading:
            continue
        edition = re.search(r'\bHackUDC 20\d\d\b', student.plain(heading))
        name, text = student.plain(link), student.plain(card)
        if edition and 2 <= len(name) <= 64 and 'Equipo:' in text and len(card.select('a[href^="https://devpost.com/software/"]')) == 1:
            row = project(name, program=edition[0], stage='proyecto', citation=text[:220])
            row['quotes']['program'] = student.plain(heading)
            # La propia tarjeta ha de identificar al creador y su universidad.
            authors = re.compile(r'(?<!\w)' + re.escape(name) + r' ?,? (?:un )?proyecto creado por '
                                 rf'(?:estudiantes?|alumn[oa]s?) de la (?P<uni>{CAMPUS}) en ' +
                                 re.escape(edition[0]) + r'\b')
            if proof := authors.search(text):
                uni = UNIVERSITIES.get(proof['uni'], proof['uni'])
                row = project(name, uni, edition[0], 'proyecto', 'student', proof[0])
            yield row


def legal_stage(row, doc, legal):
    name = row['name']
    for link in doc[2].select('a[href]'):
        if (student.plain(link) != name or not descubrir.public_url(link['href'], doc[0])
                or not link['href'].startswith('https://') or estilos.host(legal[0]) != estilos.host(link['href'])):
            continue
        if match := re.search(r'(?<!\w)' + re.escape(name) + r' (?:Ltd|S\.?L\.?U?|S\.?A\.?)\b', legal[1]):
            row.update(stage='constituida', website=link['href'])
            row['quotes'].update(stage=match[0], website=ediciones.Markup(str(link), 'a[href]'))
            return


def identity(c, row):
    uid = student.university(c, row['university'], create=False)
    return next((r['id'] for r in c.execute('SELECT id,name FROM startups WHERE university_id=?', (uid,))
                 if estilos.norm(r['name']) == estilos.norm(row['name'])),
                student.key('startup', row['name'], row['university']))


class Conflict(ValueError):
    pass


def publish(c, row, doc, legal=None):
    ident = identity(c, row)
    old = c.execute('SELECT * FROM startups WHERE id=?', (ident,)).fetchone()
    if old and old['status'] == 'archived':
        return
    if old and old['founder_basis'] != row['eligibility']:
        raise Conflict('Base fundadora en conflicto')
    if old and estilos.norm(old['program_or_hackathon'] or '') != estilos.norm(row['program']):
        # La migración de una semilla corrige el concurso por el programa de origen.
        if old['source_url'] != doc[0] or c.execute(
            "SELECT 1 FROM evidence WHERE startup_id=? AND field_path='university'", (ident,)).fetchone():
            raise Conflict('Programa en conflicto')
    if old and old['stage'] != row['stage'] and (old['source_url'] != doc[0] or old['stage'] != 'proyecto'):
        raise Conflict('Etapas distintas')
    c.execute("""INSERT INTO startups(id,name,university_id,program_or_hackathon,founder_basis,stage,source_url,website,reconfirm_due_at)
        VALUES(?,?,?,?,?,?,?,?,datetime('now','+6 months')) ON CONFLICT(id) DO UPDATE SET
        stage=excluded.stage,program_or_hackathon=excluded.program_or_hackathon""",
        (ident, row['name'], student.university(c, row['university']), row['program'], row['eligibility'],
         row['stage'], doc[0], row.get('website')))
    fields = {k: (row[k], quote) for k, quote in row['quotes'].items()}
    if legal:
        proof = student.proof(c, 'startup', ident, legal, 'stage', *fields.pop('stage'))
    student.verify(c, 'startup', ident, doc, fields)
    if legal:
        c.execute('''INSERT OR IGNORE INTO revision_evidence SELECT max(id),? FROM revisions
                     WHERE startup_id=? AND actor='student' ''',
                  (proof, ident))
    return ident


def review_fields(name, fields, draft):
    """Citas revisadas por una persona. Nunca completar con texto de otra propuesta."""
    stage = fields['etapa']
    origin = fields.get('cita_origen') or draft.get('quotes', {}).get('program') or fields['cita']
    quotes = (fields['cita'], fields['cita_etapa'], origin)
    if not all(name in q for q in quotes):
        raise ValueError('Cada cita debe identificar el proyecto')
    if draft.get('name',name) != name:
        raise ValueError('La ficha no coincide con la propuesta')
    if (not re.search(r'\b(?:estudiantes?|alumn[oa]s?|students?)\b', fields['cita'], re.I)
            or not re.search(r'\b(?:(?:co)?fund(?:ador|ad[ao]|ó|aron)|cre(?:ad[ao]|ó|aron)|ide(?:ad[ao]|ó|aron)|iniciaron)', fields['cita'], re.I)
            or re.search(r'\b(?:no|nunca|tampoco)\b', fields['cita'], re.I)):
        raise ValueError('Falta el vínculo fundador')
    if not re.search({'proyecto': r'proyecto|prototipo', 'constituida': r'constituid[oa]|S\.L\.|Ltd',
                      'pre-seed': r'pre-seed'}[stage], fields['cita_etapa'], re.I):
        raise ValueError('Etapa sin respaldo')
    if fields['programa'] not in origin or fields['universidad'] not in origin:
        raise ValueError('Indica --cita-origen con proyecto, universidad y programa')
    return origin


def reviewed(c, src, doc):
    """Compatibilidad con altas aprobadas por el revisor local."""
    if src.get('adapter') == 'reviewed' and c.execute("""SELECT 1 FROM approved_sources a
          JOIN evidence e ON a.id=e.startup_id WHERE a.kind='startup' AND a.id=? AND e.source_url=?
          AND e.document_sha256=? AND e.field_path='eligibility' AND e.quote=?""",
          (src['id'], doc[0], sha256(doc[1].encode()).hexdigest(), src['quote'])).fetchone():
        c.execute('UPDATE startups SET checked_at=? WHERE id=?', (student.now(), src['id']))
        return
    row = project(src['name'], src['university'], src['program'], src['stage'], 'student', src['quote'])
    row['quotes'].update(program=src['program'], stage=src['stageQuote'])
    if src.get('adapter') == 'reviewed':
        row['quotes']['university'] = src.get('originQuote') or src['university']
        row['quotes']['program'] = src.get('originQuote') or src['program']
    else:
        row['quotes'].pop('university')
    row['website'] = src.get('website')
    return publish(c, row, doc)


REQUIRED = ('university', 'program', 'eligibility', 'stage')


def record(c, doc, row, legal=None, seed=False):
    """Conservar el borrador más completo sin sumar pruebas de distintas noticias."""
    row['missing'] = [k for k in REQUIRED if not row.get(k)]
    if row.pop('ambiguous', False):
        row['missing'].append('Hay pruebas contradictorias en la misma noticia')
    if row.get('program') == 'iGEM':
        # Competición académica. Que haya equipo estudiantil no indica un proyecto emprendedor.
        row['missing'].append('Competición académica sin prueba de emprendimiento')
    site = SITES.get(estilos.host(doc[0]))
    scope = UNIVERSITIES[site] if site else row.get('program')
    subject = student.key('project', estilos.norm(row['name']), scope)
    row['sourceId'] = subject
    previous = c.execute("""SELECT 'cola:'||id ticket,source,draft FROM review_queue q
                         WHERE identity_key=? AND NOT EXISTS (
                           SELECT 1 FROM decisions WHERE ticket='cola:'||q.id)""", (subject,)).fetchone()
    if not row['missing']:
        try:
            ident = publish(c, row, doc, legal)
        except Conflict as exc:
            row['missing'].append(str(exc))
        else:
            if ident and seed:
                c.execute("INSERT OR IGNORE INTO origins VALUES('startups',?,'manual')", (ident,))
            if previous and ident:
                revision.close(c, previous['ticket'], 'verified', 'sistema', 'Origen acreditado', ident)
            return
    elif site and c.execute('SELECT 1 FROM startups WHERE id=?', (identity(c, dict(row, university=scope)),)).fetchone():
        return
    if previous and previous['source'] != doc[0] and len(json.loads(previous['draft'])['missing']) <= len(row['missing']):
        return
    if isinstance(row['quotes'].get('website'), ediciones.Markup):
        del row['website'], row['quotes']['website']
    student.hold(c, 'startup', doc[0], 'project', row)


def process(c, doc, src):
    url, _, soup = doc
    site = SITES.get(estilos.host(url))
    if not site:
        if estilos.host(url) != 'hackudc.com' or not c.execute("""SELECT 1 FROM organization_channels ch
                JOIN organizations o ON o.id=ch.organization_id WHERE o.status='active' AND ch.enabled
                AND ch.verified_at IS NOT NULL AND ch.url=?""", (url,)).fetchone():
            return
    c.execute("""CREATE TABLE IF NOT EXISTS startup_pages(
        url TEXT PRIMARY KEY,digest TEXT NOT NULL,checked_at TEXT NOT NULL,projects INTEGER NOT NULL)""")
    blocks = [student.plain(n) for n in soup.select('h1,h2,p,li') if not n.find_parent(['nav','aside','footer'])
              and not n.find(['li','p']) and 5 <= len(n.get_text()) <= 2200]
    legal = student.document(src['legal']) if src.get('legal') else None
    content = [blocks if site else [student.plain(n) for n in soup.select('h2,article')],
               legal[1] if legal else None,
               [(student.plain(a), a['href']) for a in soup.select('a[href]')] if legal or not site else None]
    digest = sha256(json.dumps(content, ensure_ascii=False).encode()).hexdigest()
    c.execute('UPDATE startups SET checked_at=? WHERE source_url=?', (student.now(), url))
    if c.execute('UPDATE startup_pages SET checked_at=? WHERE url=? AND digest=?',
                 (student.now(), url, digest)).rowcount:
        return
    candidates = extract(blocks, site) if site else results(doc)
    rows = {}
    for row in candidates:
        key = estilos.norm(row['name'])
        previous = rows.get(key)
        if previous and any(previous.get(k) and row.get(k) and previous[k] != row[k] for k in REQUIRED):
            previous['ambiguous'] = True
        elif not previous or (not previous.get('ambiguous') and len(row['quotes']) > len(previous['quotes'])):
            rows[key] = row
    for row in rows.values():
        if legal:
            legal_stage(row, doc, legal)
        record(c, doc, row, legal if row.get('website') else None, src.get('adapter') == 'startup_seed')
    c.execute('INSERT OR REPLACE INTO startup_pages VALUES(?,?,?,?)', (url, digest, student.now(), len(rows)))


def links(doc):
    url, _, soup = doc
    if '/rss/' in url:
        xml = estilos.fetch(url, binary=True)[0]
        for item in ElementTree.fromstring(xml).findall('.//item'):
            try:
                day = parsedate_to_datetime(item.findtext('pubDate') or '').date()
            except (TypeError, ValueError, OverflowError):
                day = None
            yield item.findtext('title') or '', item.findtext('link') or '', day
    else:
        for a in soup.select('a[href]'):
            if (not a.find_parent(['nav','footer','aside']) and not a.find_parent(attrs={'role':'navigation'})
                    and (not a.find_parent('header') or a.find_parent('article'))):
                yield student.plain(a), a['href'], None


def promising(title):
    if re.search(r'm[oó]dulo|inscri|convocatoria|plazo|start[ -]?up ol[eé]|[Mm]áster en startup|'
                 r'jornada|visita|gala |formación|encuesta|informe|provisional|resolución|listado|en imágenes|erasmus', title, re.I):
        return False
    return bool(re.search(r'\b(?:proyectos?|start[ -]?ups?|spin.off)\b.{0,75}\b(?:de estudiantes|cread|fundad|impulsad|'
                          r'ganad|premiad|finalista|vinculad|con más proyección)|(?:ganan?|ganadores?|finalistas?)\b.{0,70}'
                          r'(?:hackath?on|dream ?big|act[uú]aupm)|premios (?:act[uú]aupm|ideas upv)|'
                          r'(?:su|del) proyecto (?-i:[A-Z])|proyecto \w+ que aspira|consigue el oro en igem|'
                          r'start[ -]?up.{0,50}(?:gana|recibe)|recibe la mención especial|reconocen \d+ proyectos|'
                          r'gana el demo day|proyectos? (?:ucm|de la ucm) en la final', title, re.I))


def watch(c, src, doc):
    url = doc[0]
    site = SITES.get(estilos.host(url))
    if estilos.host(url) == 'hackudc.com':
        process(c, doc, src)
    seen, pages, events = set(), [], 0
    today = descubrir.today()
    for title, href, day in links(doc):
        target = descubrir.public_url(href, url)
        if not target:
            continue
        target = urldefrag(target)[0]
        if target in seen or target.rstrip('/') == url.rstrip('/'):
            continue
        if site and SITES.get(estilos.host(target)) == site and promising(title):
            # Priorizar autoría y proyectos con nombre frente a los premios colectivos.
            direct = re.search(r'\b(?:cread|fundad|idead)|proyecto (?:de estudiantes|(?-i:[A-Z]))', title, re.I)
            pages.append((target, bool(direct)))
        elif revision.noise(title, target, url, today):
            continue
        elif day and day.year < today.year and not re.search(r'20\d\d', title):
            for q in c.execute(revision.OPEN + " AND reason='candidate' AND source=?", (target,)).fetchall():
                if json.loads(q['draft']).get('source') == url:
                    revision.close(c, q['ticket'], 'expired', 'sistema', 'Convocatoria de otro año en RSS')
        elif events < 15:
            events += 1
            student.hold(c, 'event', target, 'candidate', dict(source=url, quote=title, organization_id=src.get('organization_id')))
        seen.add(target)
    # Rotar incluso los errores. Un fallo de detalle no revierte el resto del índice.
    checked = dict(c.execute("SELECT url,last_attempt FROM monitored WHERE kind='startup_detail'"))
    for target, _ in sorted(pages, key=lambda p: (checked.get(p[0], ''), not p[1]))[:6]:
        detail = dict(url=target, adapter='startup_detail')
        c.execute('SAVEPOINT project_page')
        try:
            article = student.document(target)
            if SITES.get(estilos.host(article[0])) != site:
                raise ValueError('Redirección fuera de la universidad')
            process(c, article, detail)
        except Exception as exc:
            c.execute('ROLLBACK TO project_page')
            article = exc
        finally:
            c.execute('RELEASE project_page')
        student.monitored(c, detail, article)
