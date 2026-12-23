"""Recorrer enlaces de vida universitaria y censos, sin inventar rutas ni convocatorias."""
import re
from collections import Counter
from urllib.parse import urldefrag,urlsplit
import agendas,campus_sources as campus,charlas,descubrir,estilos,listados

# Entrada en un portal no acredita a ninguna entidad por sí sola.
PORTAL=re.compile(
    r'(?:estudiantado|estudantado|alumnat|estudiar en la universidad|vida estudiantil|participación universitaria|'
    r'comunidad universitaria|vida al campus|vida de campus|comunitat universitària|participació estudiantil|'
    r'estudiantes?|estudiantat|estudiants|estudantes|alumnado|alumnos|ikasleak|participación (?:de estudiantes|estudiantil)|'
    r'(?:servicios y )?vida (?:universit[aáà]ria|de campus|en el campus|y cultura universitaria)|student life|vida no campus|campus life|'
    r'(?:servicios a|portal de) estudiantes|futuros estudiantes|futurs estudiants|futuros estudantes|representación estudiantil)',re.I)
GROUPS=re.compile(
    r'(?:\d+[.] +)?(?:(?:listado|registro|directorio|censo|llistat|registre|directori|listaxe|relación|guía|más información sobre) (?:de |d[’\x27])?)?'
    r'(?:(?:representación de estudiantes|delegación) y )?(?:asociaciones|associacions|asociacións|clubs?|clubes|colectivos|col·lectius|grupos)'
    r'(?: (?:de |d[’\x27]|del |do )?(?:alumnos|alumnado|estudiantes|estudiants|estudantes|estudiantado|estudiantils|estudiantiles|'
    r'estudantís|universit[aà]rias|universit[aà]ries|universitarios(?: estudiantiles)?))?|'
    r'asociaciones y colectivos|asociaciones y clubes|asociaciones de la universidad|asociaciones universitarias de estudiantes|'
    r'associacions i col·lectius|associacions d[’\x27]estudiants|asociacións de estudantes|clubs and societies|'
    r'asociacionismo(?: estudiantil)?|participación estudiantil y asociacionismo|associacionisme|asociaciones y equipos|'
    r'club(?:s|es) y (?:asociaciones|talleres|aulas|congresos)|student (?:clubs|societies|associations)|ikasle elkarteak',re.I)
TECH=re.compile(r'\b(?:IEEE|ACM|GDG on Campus|ingenier[oa]s? inform[aá]tic[oa]s?|programación competitiva|computación|informàtica|intelixencia artificial|software libre|intel·?ligència artificial|inteligencia artificial|artificial intelligence|aprendizaje automático|ciencia de datos|data science|robòtica|robótica|ciberseg(?:uridad|uretat|uridade)|hackathon|emprendimiento tecnológico)\b',re.I)
EXCLUDE=re.compile(r'\b(?:departamento|profesorado|máster|grado en|empresas|noticias|patrocinadores|egresados|inactiv[ao]|disuelt[ao])\b',re.I)
OFFICIAL={'school_news','school_visits','premios_unav','congreso_estudiantes','filosofia','olimpiadas_us','aula_emprende','ferias_upm','stem4girls'}
COLLEGES={'campus_home',*campus.FACULTIES,*listados.REGISTERS,'council','uc3m','uma','upm'}


def setup(c):
    c.execute("""CREATE TABLE IF NOT EXISTS campus_paths(
        url TEXT PRIMARY KEY,root TEXT NOT NULL,parent TEXT NOT NULL,kind TEXT NOT NULL,
        anchor TEXT NOT NULL,depth INTEGER NOT NULL,first_seen TEXT NOT NULL,seen TEXT NOT NULL,
        checked TEXT,reads INTEGER NOT NULL DEFAULT 0)""")
    c.execute("""CREATE TABLE IF NOT EXISTS campus_members(
        directory TEXT NOT NULL,organization TEXT NOT NULL,seen TEXT NOT NULL,
        PRIMARY KEY(directory,organization))""")


REGISTRY=re.compile(r'/(?:clubes|clubs|asociacionismo|associacionisme|asociaci[oó]ns?(?:es)?|associacions|student-clubs)(?:[-/]|$)',re.I)


def related(root,link):
    host=charlas.domain(root)
    target=charlas.domain(link)
    if not host or not target:return False
    if host==target:return True
    # Una facultad puede apuntar al censo central. La dirección inversa no
    # autoriza recorrer blogs, sitios de terceros ni cualquier otro subdominio.
    return (bool(re.fullmatch(r'[a-z0-9-]+\.(?:es|edu|gal|cat|eus)',target))
            and target not in {'com.es','org.es','gob.es','edu.es','nom.es'}
            and host.endswith('.'+target) and bool(REGISTRY.search(urlsplit(link).path)))


def observe(c,src,doc):
    from student import plain,now
    url,_,page=doc
    depth=src.get('depth',0)
    if not page or (not depth and src['adapter'] not in COLLEGES|OFFICIAL):return
    root=src.get('root',src.get('url',url))
    host=charlas.domain(root)
    if not host or not related(root,url):return
    if depth:
        agendas.discover(c,dict(url=root,adapter='campus_index'),doc)
    if depth>=3:return
    found=set()
    for a in page.select('a[href]'):
        label=plain(a)
        link=descubrir.public_url(a['href'],url)
        if not link:continue
        link=urldefrag(link)[0]
        p=urlsplit(link)
        if GROUPS.fullmatch(label):kind='groups'
        elif depth==0 and PORTAL.fullmatch(label):kind='portal'
        elif (src.get('kind')=='groups' and REGISTRY.search(p.path)
              and (TECH.search(label) or campus.TECH_GROUP.search(label))):kind='groups'
        else:continue
        if (p.query or p.scheme!='https' or not related(root,link) or not p.path.strip('/')
            or link.rstrip('/') in {u.rstrip('/') for u in (root,url,src.get('parent',url))}
            or agendas.MEDIA.search(p.path) or len(str(a))>4096):continue
        stamp=now()
        # Preferir el recorrido más corto. Un ciclo entre portales no puede renovar su propia raíz.
        c.execute("""INSERT INTO campus_paths(url,root,parent,kind,anchor,depth,first_seen,seen)
            VALUES(?,?,?,?,?,?,?,?) ON CONFLICT(url) DO UPDATE SET
            seen=excluded.seen,parent=excluded.parent,root=excluded.root,anchor=excluded.anchor,
            kind=excluded.kind,depth=excluded.depth WHERE excluded.depth<campus_paths.depth OR
            (excluded.root=campus_paths.root AND excluded.depth=campus_paths.depth) OR
            datetime(campus_paths.seen)<datetime('now','-15 days')""",
            (link,root,url,kind,str(a),depth+1,stamp,stamp))
        found.add(link)
        if len(found)>=5:break


def records(main):
    """Fichas o secciones consecutivas. Nunca pasar del encabezado al bloque siguiente."""
    from student import plain
    contacts=set()
    # Fichas desplegables. La acreditación y los enlaces deben estar en la misma ficha.
    for block in main.select('.ficha-body'):
        headings=block.select('.ficha-titulo')
        bodies=block.select('.ficha-detalle')
        if len(headings)!=1 or len(bodies)!=1 or block.find_parent(['aside','nav','footer','header']):continue
        name=plain(headings[0])
        description=plain(bodies[0])
        explicit=re.search(r'\b(?:asociaci[oó]n|club|equipo|colectivo) (?:estudiantil|de (?:alumnos|estudiantes))\b',description,re.I)
        if not explicit:continue
        contacts.add(id(block))
        anchors=bodies[0].select('li a[href^="https://"],li a[href^="http://"]')
        yield name,anchors,explicit[0]
    for heading in main.select('h2,h3,h4,div.h4'):
        if heading.find_parent(['aside','nav','footer','header','li','tr']):continue
        name=plain(heading)
        if not re.search(r'\b(?:asociaci[oó]n|associaci[oó]|club|agrupaci[oó]n|student branch)\b',name,re.I):continue
        for sibling in heading.find_next_siblings(limit=3):
            if sibling.name not in ('ul','p') or sibling.select_one('h1,h2,h3,h4,.h4'):break
            if sibling.name!='ul':continue
            contacts.add(id(sibling))
            links=[a for a in sibling.select('a[href]') if re.fullmatch(
                r'(?:web(?: oficial)?(?: de .+)?|página web|sitio web|https?://\S+|(?:instagram|twitter|github|linkedin)(?: .*)?|@\w+)',plain(a),re.I)]
            yield name,links,None
            break
    for block in main.select('article,li,tr,.card'):
        if block.find_parent(['aside','nav','footer']) or block.select_one('article,li,tr,.card'):continue
        if any(id(parent) in contacts for parent in block.parents):continue
        names=block.select('h2,h3,h4,th,strong') or block.select('a[href]')
        if len(names)!=1:continue
        for_name=names[0]
        links=[a for a in block.select('a[href]') if a==for_name or for_name in a.parents or a in for_name.parents
               or re.fullmatch(r'(?:web|sitio web|página web|web oficial|instagram|github|twitter|x|linkedin|https?://\S+)',plain(a),re.I)]
        yield plain(for_name),links,None


def cards(c,src,doc):
    from student import plain,organization,supplement,now
    url,text,page=doc
    main=page.select_one('main,[role=main],#content,#contenido') or page
    headers=[plain(h) for h in main.select('h1,h2,h3,.h4') if GROUPS.fullmatch(plain(h))]
    if not headers:return
    # Evitar atribuir a un club todas las redes de la universidad o de una tarjeta vecina.
    for name,anchors,scope in records(main):
        if (not 5<=len(name)<=130 or name not in text or not (TECH.search(name) or campus.TECH_GROUP.search(name) or scope and re.search(r'\b(?:IA|AI)\b',name))
            or campus.OUTSIDE.search(name) or EXCLUDE.search(name) or charlas.TALK.search(name)):continue
        links=[]
        for a in anchors:
            target=descubrir.public_url(re.sub('^http:', 'https:', a['href']),url)
            if (not target or related(src['root'],target) or REGISTRY.search(urlsplit(target).path)
                or charlas.domain(target) in charlas.PLATFORMS or urlsplit(target).query):continue
            links.append(a)
        uni=src.get('university')
        if not uni:
            candidates={n for n, in c.execute('SELECT name FROM universities') if n in text}
            if len(candidates)!=1:continue
            uni=candidates.pop()
        # Para abreviaturas exigir ya el mismo canal y la misma universidad.
        from student import university
        aliases={estilos.norm(name.partition(' (')[0])}
        aliases.update(estilos.norm(v) for v in re.findall(r'\(([A-Z0-9]{3,15})\)',name))
        hosts={charlas.domain(re.sub('^http:', 'https:', a['href'])) for a in links}
        matches={oid for oid,label,link in c.execute('''SELECT o.id,o.name,ch.url FROM organizations o
            JOIN organization_channels ch ON ch.organization_id=o.id
            WHERE o.status='active' AND o.university_id=? AND ch.enabled AND ch.verified_at IS NOT NULL''',
            (university(c,uni),)) if estilos.norm(label) in aliases and charlas.domain(link) in hosts}
        # Guardar solo la evidencia pública útil, sin el resto de datos de contacto.
        evidence=(url,' · '.join(filter(None,[headers[0],name,scope])),None)
        if len(matches)==1:
            oid=next(iter(matches))
            supplement(c,'organization',oid,evidence,'directoryAlias',name,name)
        elif not matches and (scope or re.search(r'estudian|estudan|alumn[oa]|student|ikasle',headers[0]+' '+name,re.I)):
            oid=organization(c,evidence,name,'Asociación estudiantil',name,uni)
        else:continue
        if not c.execute("SELECT 1 FROM organizations WHERE id=? AND status='active'",(oid,)).fetchone():continue
        supplement(c,'organization',oid,evidence,'studentDirectory',scope or headers[0],scope or headers[0])
        c.execute("INSERT OR REPLACE INTO campus_members VALUES(?,?,?)",(src['url'],oid,now()))
        charlas.links_in_card(c,oid,url,links)


def scan(c,config):
    from student import each,now
    roots={s['url']:s for group in ('directories','watch') for s in config.get(group,[])}
    selected=[]
    used=Counter()
    for row in c.execute("""SELECT p.* FROM campus_paths p LEFT JOIN monitored m ON m.url=p.url
        WHERE datetime(p.seen)>=datetime('now','-15 days') AND
        (m.failures IS NULL OR m.failures=0 OR datetime(m.last_attempt)<datetime('now','-24 hours'))
        ORDER BY p.checked IS NOT NULL,p.checked,p.kind,p.url"""):
        src=dict(row)
        link=src['url']
        root=src['root']
        if root not in roots or link in roots or used[charlas.domain(root)]>=3:continue
        if roots[root]['adapter'] not in COLLEGES|OFFICIAL or not related(root,link):continue
        used[charlas.domain(root)]+=1
        selected.append(dict(src,university=roots[root].get('university'),adapter='campus_index',_channel=root))
        if len(selected)>=36:break
    def parse(c,src,doc):
        if not related(src['root'],doc[0]):raise ValueError('Directorio fuera de ámbito')
        observe(c,src,doc)
        if src['kind']=='groups':cards(c,src,doc)
        c.execute("UPDATE campus_paths SET checked=?,reads=reads+1 WHERE url=?",(now(),src['url']))
    if selected:each(c,selected,parse)


def metrics(c):
    row=c.execute("""SELECT count(*),sum(reads>0),sum(reads>1),count(DISTINCT root)
        FROM campus_paths WHERE datetime(seen)>=datetime('now','-15 days')""").fetchone()
    return dict(enlaces=row[0],leidos=row[1] or 0,releidos=row[2] or 0,raices=row[3],
        colectivos=c.execute("""SELECT count(DISTINCT organization) FROM campus_members m JOIN organizations o
            ON o.id=m.organization WHERE o.status='active' AND datetime(m.seen)>=datetime('now','-15 days')""").fetchone()[0])


def trace(c,directory):
    path=[]
    for _ in range(3):
        row=c.execute('SELECT parent FROM campus_paths WHERE url=?',(directory,)).fetchone()
        if not row or row[0] in path:break
        path.insert(0,row[0])
        directory=row[0]
    return path
