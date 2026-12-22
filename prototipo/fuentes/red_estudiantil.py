"""Recorrer enlaces de vida universitaria y censos, sin inventar rutas ni convocatorias."""
import re
from collections import Counter
from urllib.parse import urldefrag,urlsplit
import agendas,campus_sources as campus,charlas,descubrir,estilos,listados

# Entrada en un portal no acredita a ninguna entidad por sí sola.
PORTAL=re.compile(r"(?:estudiantes|estudiantat|estudiants|estudantes|alumnado|alumnos|ikasleak|participación (?:de estudiantes|estudiantil)|(?:servicios y )?vida (?:universit[aáà]ria|de campus)|student life|vida no campus|campus life)",re.I)
GROUPS=re.compile(r"participación estudiantil y asociacionismo|(?:(?:listado|registro|directorio|censo|llistat|registre|directori) (?:de |d['’]))?(?:(?:representación de estudiantes|delegación) y )?(?:asociaciones|associacions|asociacións|clubs?|colectivos|col·lectius|grupos)(?: (?:de |d['’]|del |do )?(?:alumnos|alumnado|estudiantes|estudiants|estudantes|estudiantado|estudiantils|estudiantiles|estudantís|universit[aà]rias|universit[aà]ries))?|student (?:clubs|societies|associations)|ikasle elkarteak",re.I)
TECH=re.compile(r'\b(?:IEEE|ACM|GDG on Campus|programación competitiva|computación|informàtica|intelixencia artificial|software libre|robótica|ciberseguridade|hackathon|emprendimiento tecnológico)\b',re.I)
EXCLUDE=re.compile(r'\b(?:departamento|profesorado|máster|grado en|empresas|noticias|patrocinadores|egresados|inactiv[ao]|disuelt[ao])\b',re.I)
OFFICIAL={'school_news','school_visits','premios_unav','congreso_estudiantes','filosofia','olimpiadas_us','aula_emprende','ferias_upm','stem4girls'}
COLLEGES={*campus.FACULTIES,*listados.REGISTERS,'council','uc3m','uma','upm'}


def setup(c):
    c.execute("""CREATE TABLE IF NOT EXISTS campus_paths(
        url TEXT PRIMARY KEY,root TEXT NOT NULL,parent TEXT NOT NULL,kind TEXT NOT NULL,
        anchor TEXT NOT NULL,depth INTEGER NOT NULL,first_seen TEXT NOT NULL,seen TEXT NOT NULL,
        checked TEXT,reads INTEGER NOT NULL DEFAULT 0)""")
    c.execute("""CREATE TABLE IF NOT EXISTS campus_members(
        directory TEXT NOT NULL,organization TEXT NOT NULL,seen TEXT NOT NULL,
        PRIMARY KEY(directory,organization))""")


def observe(c,src,doc):
    from student import plain,now
    url,_,page=doc
    depth=src.get('depth',0)
    if not page or (not depth and src['adapter'] not in COLLEGES|OFFICIAL):return
    root=src.get('root',src.get('url',url))
    host=charlas.domain(root)
    if not host or charlas.domain(url)!=host:return
    if depth:
        agendas.discover(c,dict(url=root,adapter='campus_index'),doc)
    if depth>=3:return
    found=set()
    for a in page.select('a[href]'):
        label=plain(a)
        if GROUPS.fullmatch(label):kind='groups'
        elif depth==0 and PORTAL.fullmatch(label):kind='portal'
        else:continue
        link=descubrir.public_url(a['href'],url)
        if not link:continue
        link=urldefrag(link)[0]
        p=urlsplit(link)
        if (p.query or p.scheme!='https' or host!=charlas.domain(link) or not p.path.strip('/')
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


def cards(c,src,doc):
    from student import plain,organization,supplement,now
    url,text,page=doc
    main=page.select_one('main,[role=main],#content,#contenido') or page
    headers=[plain(h) for h in main.select('h1,h2') if GROUPS.fullmatch(plain(h))]
    if not headers:return
    # Evitar atribuir a un club todas las redes de la universidad o de una tarjeta vecina.
    for block in main.select('article,li,tr,.card'):
        if block.find_parent(['aside','nav','footer']) or block.select_one('article,li,tr,.card'):continue
        names=block.select('h2,h3,h4,th,strong')
        if not names:names=block.select('a[href]')
        if len(names)!=1:continue
        name=plain(names[0])
        if (not 5<=len(name)<=130 or name not in text or not (TECH.search(name) or campus.TECH_GROUP.search(name))
            or campus.OUTSIDE.search(name) or EXCLUDE.search(name) or charlas.TALK.search(name)):continue
        # Un listado de asociaciones profesionales, empresas o titulaciones no es elegible.
        if not re.search(r'estudian|estudan|estudiant|alumn[oa]|student|ikasle',headers[0]+' '+name,re.I):continue
        links=[]
        for a in block.select('a[href]'):
            if not (a==names[0] or names[0] in a.parents or a in names[0].parents or
                    re.fullmatch(r'(?:web|sitio web|página web|web oficial|instagram|github|twitter|x|linkedin|https?://\S+)',plain(a),re.I)):continue
            target=descubrir.public_url(a['href'],url)
            if (not target or charlas.domain(target)==charlas.domain(url)
                or charlas.domain(target) in charlas.PLATFORMS or urlsplit(target).query):continue
            links.append(a)
        uni=src.get('university')
        if not uni:
            candidates={n for n, in c.execute('SELECT name FROM universities') if n in text}
            if len(candidates)!=1:continue
            uni=candidates.pop()
        oid=organization(c,doc,name,'Asociación estudiantil',name,uni)
        if not c.execute("SELECT 1 FROM organizations WHERE id=? AND status='active'",(oid,)).fetchone():continue
        supplement(c,'organization',oid,doc,'studentDirectory',headers[0],headers[0])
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
        if roots[root]['adapter'] not in COLLEGES|OFFICIAL or charlas.domain(link)!=charlas.domain(root):continue
        used[charlas.domain(root)]+=1
        selected.append(dict(src,university=roots[root].get('university'),adapter='campus_index',_channel=root))
        if len(selected)>=36:break
    def parse(c,src,doc):
        if charlas.domain(doc[0])!=charlas.domain(src['root']):raise ValueError('Directorio fuera de ámbito')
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
