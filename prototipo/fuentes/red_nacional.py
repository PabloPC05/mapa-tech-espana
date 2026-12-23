"""Cruce de directorios públicos. Una universidad acredita el dominio, nunca la audiencia."""
import re
from urllib.parse import urlsplit
import charlas, estilos, geografia, listados

ROOTS={'crue','symposium_network','esn'}
# El dominio debe ser de la institución, no el de un proveedor de páginas de terceros.
SITE=re.compile(r'[a-z0-9][a-z0-9-]+\.(?:es|edu|cat|eus|gal|net|org|com)')
AGENDA=re.compile(r'(?:eventos|agenda|esdeveniments|myevent|eventum|actos|symposium|events)\.(.+)')


def setup(c):
    c.execute("""CREATE TABLE IF NOT EXISTS national_sites(
        directory TEXT NOT NULL,kind TEXT NOT NULL,site TEXT NOT NULL, label TEXT NOT NULL,
        anchor TEXT NOT NULL,seen TEXT NOT NULL,PRIMARY KEY(directory,site))""")

    c.execute("""CREATE TABLE IF NOT EXISTS campus_homes(
        directory TEXT NOT NULL,listed TEXT PRIMARY KEY,canonical TEXT NOT NULL,seen TEXT NOT NULL)""")


def site(href,*,campus=False):
    if not isinstance(href,str) or not href.strip().startswith(('http://','https://')):return
    url=re.sub('^http:', 'https:',href.strip())
    domain=charlas.domain(url)
    if not domain:return
    p=urlsplit(url)
    if p.query or p.fragment:return
    if not p.path.strip('/') or campus and re.fullmatch('/(?:es|ca|gl|eu|en)/?',p.path):return domain


def directory(c,src,doc):
    from student import now
    url,_,page=doc
    if not page or url.rstrip('/')!=src['url'].rstrip('/'):raise ValueError('Directorio fuera de ámbito')
    kind=src['adapter']
    if kind=='esn':return sections(c,src,doc)
    entries=list(sites(kind,page))
    if not entries:raise ValueError('Directorio universitario sin sitios identificados')
    c.execute("DELETE FROM national_sites WHERE datetime(seen)<datetime('now','-30 days')")
    c.execute("DELETE FROM campus_homes WHERE datetime(seen)<datetime('now','-30 days')")
    for domain,name,anchor in entries:
        c.execute('INSERT OR REPLACE INTO national_sites VALUES(?,?,?,?,?,?)',
                  (src['url'],kind,domain,name,anchor,now()))


def sites(kind,page):
    from student import plain
    selector='tr.rowComunidad' if kind=='crue' else 'ul.symc-cl__grid li'
    for block in page.select(selector):
        a=block.select_one('.col4 a[href]' if kind=='crue' else 'a[href]')
        if not a:continue
        domain=site(a['href'],campus=kind=='crue')
        if not domain:continue
        if kind=='crue':
            label=block.select_one('.col1')
            if not label or not SITE.fullmatch(domain) or domain in {'edu.es','com.es','org.es','gob.es','nom.es'}:continue
            name=plain(label)
        else:
            if not AGENDA.fullmatch(domain) or not a.img:continue
            name=a.img.get('alt','').strip()
        if not name or len(str(block))>5000:continue
        yield domain,name,str(block)


def matched(entries,roots,known):
    for host,(directory,anchor,label) in sorted(entries.items()):
        match=AGENDA.fullmatch(host)
        if directory!=roots['symposium_network'] or not match or host in known:continue
        college=entries.get(match[1])
        # Algunas universidades constan con .es en CRUE y con .edu en la red.
        # Exigir además la misma denominación completa en ambos directorios.
        if not college and match[1].endswith('.edu'):
            college=entries.get(match[1][:-4]+'.es')
            if not college or estilos.norm(label)!=estilos.norm(college[2]):continue
        if not college or college[0]!=roots['crue']:continue
        yield 'https://'+host+'/sitemap.xml',[college[:2],(directory,anchor)]


def listing_host(domain,tree):
    """Un único subdominio de agenda hermano, acreditado por el índice de la universidad."""
    import symposium
    match=AGENDA.fullmatch(domain)
    if not match or not SITE.fullmatch(match[1]):return domain
    candidates=set()
    for node in tree.findall('./{*}url/{*}loc'):
        href=(node.text or '').strip()
        try:host=estilos.host(href)
        except ValueError:continue
        other=AGENDA.fullmatch(host)
        if other and other[1]==match[1] and symposium.PATH.fullmatch(urlsplit(href).path):
            candidates.add(host)
    return next(iter(candidates)) if len(candidates)==1 else domain


def section_label(url):
    """Recuperar una celda vacía únicamente con la firma de la web enlazada."""
    from student import document,plain
    try:final,_,page=document(url)
    except Exception:return
    domain=charlas.domain(url)
    if charlas.domain(final)!=domain:return
    brand=estilos.norm(domain.split('.')[0])
    for node in page.select('title,h1,h2,h3,footer a,#site-name'):
        for label in re.split(r'\s+[|—–]\s+',plain(node)):
            if not re.fullmatch(r'ESN [\w .-]{2,62}',label):continue
            if estilos.norm(label)==brand or (len(brand)>=9 and estilos.norm(label).startswith(brand)):
                return label,(final,plain(node),node.name)


def existing_section(c,city,uni,link):
    """No duplicar una sección ya identificada en la universidad."""
    from student import town,university
    code=town(c,city)
    uid=university(c,uni)
    if not code:return set()
    rows=c.execute("""SELECT o.id,o.name,o.university_id,ch.url FROM organizations o
               LEFT JOIN organization_channels ch ON ch.organization_id=o.id AND ch.enabled AND ch.kind='website'
               WHERE o.status='active' AND o.municipality_id=?""",(code,))
    return {oid for oid,label,institution,site in rows if re.search(r'\bESN\b|Erasmus Student Network',label,re.I)
            and (institution==uid or (link and site and charlas.domain(site)==charlas.domain(link)))}


def sections(c,src,doc):
    from student import organization,supplement,plain,hold,channel,reviewed
    url,_,page=doc
    rows=page.select('tr:has(td.views-field-field-section)')
    if not rows:raise ValueError('Directorio de secciones desconocido')
    lookups=0
    for row in rows:
        def value(cls):
            node=row.select_one('td.views-field-'+cls)
            return plain(node) if node else ''
        name=value('field-section')
        uni=value('field-universidad')
        city=value('city')
        # La celda de contacto queda fuera del documento y de las citas.
        fragment=' · '.join([name,uni,city])
        a=row.select_one('td.views-field-field-web a[href]')
        link=None
        if a:
            domain=site(a['href'])
            if domain and SITE.fullmatch(domain) and domain.startswith('esn') and domain==plain(a).lower().removeprefix('www.').rstrip('/'):
                link=re.sub('^http:', 'https:',a['href'].strip())
        town=geografia.canonical_city(city)
        source=(url,fragment,'tr .views-field-field-section')
        identity=source
        if not name and link and uni and lookups<8:
            lookups+=1
            name,identity=section_label(link) or ('',source)
        if not re.fullmatch(r'ESN\s+.{2,90}',name,re.I) or not uni:
            src['_partial']=True
            if city:hold(c,'organization',url,'section_without_name',dict(city=city,university=uni))
            continue
        candidates=existing_section(c,town,uni,link)
        if len(candidates)>1:
            src['_partial']=True
            hold(c,'organization',url,'shared_section',dict(city=city,university=uni))
            continue
        existing=next(iter(candidates),None)
        if existing and c.execute("SELECT kind FROM organizations WHERE id=?",(existing,)).fetchone()[0]!='Sección estudiantil':
            if reviewed(c,'organization',existing):continue
            oid=existing
            supplement(c,'organization',oid,identity,'directoryAlias',name,name)
            if listados.seen_groups.get() is not None:listados.seen_groups.get().add(oid)
        else:
            oid=organization(c,identity,name,'Sección estudiantil',name,uni,town,ident=existing)
        if not c.execute("SELECT 1 FROM organizations WHERE id=? AND status='active'",(oid,)).fetchone():continue
        if link:
            channel(c,oid,link,url)
            c.execute("UPDATE organizations SET website=coalesce(website,?) WHERE id=? AND status='active'",(link,oid))
        supplement(c,'organization',oid,source,'university',uni,uni)
        if town:supplement(c,'organization',oid,source,'city',town,city)
        if link:supplement(c,'organization',oid,(url,str(a),'td.views-field-field-web a'),'website',link,a['href'])


def network(c,config):
    """Únicamente cruces recientes entre los dos directorios autorizados."""
    roots={s['adapter']:s['url'] for s in config.get('directories',[]) if s.get('adapter') in ROOTS}
    if not {'symposium_network','crue'}<=roots.keys():return
    known={charlas.domain(s['url']) for s in config.get('watch',()) if s.get('adapter')=='symposium'}
    rows=c.execute("""SELECT site,directory,anchor,kind,label FROM national_sites
                      WHERE datetime(seen)>=datetime('now','-15 days') ORDER BY site""")
    entries={host:(root,tag,label) for host,root,tag,kind,label in rows if roots.get(kind)==root}
    yield from matched(entries,roots,known)


def scan(c,config,*,only=None):
    """Los índices ya configurados conservan su atribución original y su presupuesto."""
    from student import each,now
    import symposium
    known={charlas.domain(s['url']) for s in config.get('watch',[]) if s.get('adapter')=='symposium'}
    pending=[]
    batches=[]
    for url,proofs in network(c,config):
        if only is not None and url not in only:continue
        last=c.execute("""SELECT last_attempt,failures,datetime(last_attempt)>datetime('now','-24 hours')
                          FROM monitored WHERE url=?""",(url,)).fetchone()
        if only is None and last and last[1] and last[2]:continue
        pending.append(dict(adapter='symposium',url=url,_channel=proofs[1][0],
            collect=batches,network=proofs,last=last[0] if last else ''))
    def index(c,src,doc):
        if estilos.host(doc[0])!=estilos.host(src['url']):
            if charlas.domain(doc[0]) in known:return
            raise ValueError('Cambio de agenda nacional')
        symposium.index(c,src,doc)
        c.execute('INSERT OR REPLACE INTO discovered_agendas VALUES(?,?,?,?)',
                  (src['_channel'],src['url'],src['network'][1][1],now()))
    each(c,sorted(pending,key=lambda s:(s['last'],s['url']))[:16],index)

    # Intercalar dominios mantiene acotadas las lecturas concurrentes y reparte la primera vuelta.
    from itertools import zip_longest
    from student import supplement
    def parse(c,src,doc):
        symposium.detail(c,src,doc)
        for (eid,) in c.execute("SELECT id FROM events WHERE status='active' AND source_url=? AND id IN (SELECT event FROM observed_links WHERE source=?)",
                                (doc[0],src['_listing'])):
            for root,anchor in src['network']:
                supplement(c,'event',eid,(root,anchor,'directorio universitario'),'agendaDirectory',src['_listing'],anchor)
    each(c,[s for group in zip_longest(*batches) for s in group if s],parse)


def destination(src,doc):
    """La propia web debe redirigir y confirmar la identidad de la universidad."""
    from student import plain
    final,_,page=doc
    before=charlas.domain(src['url'])
    after=charlas.domain(final)
    if not before or not after or not page or urlsplit(final).query:return
    if after==before or after=='web.'+before:return final
    # El cambio de TLD conserva la etiqueta y exige el nombre completo en la página.
    if not SITE.fullmatch(after) or after.partition('.')[0]!=before.partition('.')[0]:return
    label=estilos.norm(src['university'])
    if len(label)<=10:return
    if any(label in estilos.norm(plain(h)) for h in page.select('title,h1')):return final
    if any(label==estilos.norm(img['alt']) for img in page.select('header img[alt],footer img[alt]')):return final


def ancestry(c,home):
    rows=c.execute("""SELECT directory,listed FROM campus_homes WHERE canonical=?
        AND datetime(seen)>=datetime('now','-15 days')""",(home,)).fetchall()
    if len(rows)!=1:return []
    root,listed=rows[0]
    return [root,listed] if home!=listed else [root]


def campuses(c,config,limit=24):
    """Recorrer las webs anunciadas en CRUE, por turnos. No inferir sedes de sus domicilios."""
    from bs4 import BeautifulSoup
    from student import each,now
    import red_estudiantil,agendas
    roots={s['url'] for s in config['directories'] if s['adapter']=='crue'}
    if not roots:return config
    known={s['url'].rstrip('/') for group in ('directories','watch') for s in config[group]}
    candidates=[]
    for parent,site_name,label,anchor in c.execute("""SELECT directory,site,label,anchor FROM national_sites
            WHERE kind='crue' AND datetime(seen)>=datetime('now','-15 days') ORDER BY site"""):
        if parent not in roots:continue
        row=BeautifulSoup(anchor,'html.parser')
        a=row.select_one('.col4 a[href]')
        if not a or site(a['href'],campus=True)!=site_name:continue
        link=re.sub('^http:', 'https:',a['href'].strip()).rstrip('/')+'/'
        if link.rstrip('/') in known:continue
        area=row.select_one('.col3')
        candidates.append(dict(adapter='campus_home',url=link,university=label,_channel=parent,
                               area=area.get_text(strip=True) if area else ''))
    # Alternar provincias antes de repetir una, sin usar la ciudad como sede de eventos.
    from collections import Counter
    recent=dict(c.execute("SELECT url,last_attempt FROM monitored WHERE kind='campus_home'"))
    turns=Counter()
    due=[]
    for src in sorted(candidates,key=lambda s:(recent.get(s['url'],''),s['url'])):
        last=recent.get(src['url'])
        if last and c.execute("SELECT datetime(?)>datetime('now','-3 days')",(last,)).fetchone()[0]:continue
        code=src['area']
        due.append((turns[code],src))
        turns[code]+=1

    def parse(c,src,doc):
        final=destination(src,doc)
        if not final:raise ValueError('Redirección ajena a la universidad')
        c.execute('INSERT OR REPLACE INTO campus_homes VALUES(?,?,?,?)',(src['_channel'],src['url'],final,now()))
        red_estudiantil.observe(c,dict(src,url=final),doc)
        agendas.discover(c,dict(url=final,adapter='campus_index'),doc)

    each(c,[s for _,s in sorted(due,key=lambda pair:pair[0])[:limit]],parse)
    canonical=dict(c.execute("SELECT listed,canonical FROM campus_homes WHERE datetime(seen)>=datetime('now','-15 days')"))
    homes=[dict(s,url=canonical[s['url']]) for s in candidates if s['url'] in canonical and
           canonical[s['url']].rstrip('/') not in known]
    return dict(config,directories=config['directories']+homes)


def metrics(c):
    sources=dict(c.execute("""SELECT kind,count(*) FROM national_sites
        WHERE datetime(seen)>=datetime('now','-15 days') GROUP BY kind"""))
    agendas=c.execute("""SELECT count(DISTINCT a.url) FROM discovered_agendas a
        WHERE datetime(a.seen)>=datetime('now','-15 days') AND EXISTS
        (SELECT 1 FROM national_sites s WHERE s.kind='symposium_network' AND s.directory=a.directory)""").fetchone()[0]
    sections=c.execute("""SELECT count(DISTINCT o.id),count(DISTINCT ch.url),count(DISTINCT o.municipality_id),
        count(DISTINCT m.region) FROM listing_members l JOIN organizations o ON o.id=l.entity_id
        LEFT JOIN municipalities m ON m.id=o.municipality_id
        LEFT JOIN organization_channels ch ON o.id=ch.organization_id AND ch.source_url=l.url
            AND ch.verified_at IS NOT NULL AND ch.enabled AND ch.kind='website'
        WHERE l.scope='esn' AND l.missing_since IS NULL AND o.status='active'""").fetchone()
    homes=c.execute("""SELECT count(*) FROM monitored WHERE kind='campus_home'
        AND datetime(last_ok)>=datetime('now','-15 days')""").fetchone()[0]
    return dict(universidades=sources.get('crue',0),portadas_leidas=homes,agendas_verificadas=agendas,
                secciones=sections[0],webs=sections[1],municipios=sections[2],territorios=sections[3])
