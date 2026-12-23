"""Observaciones de listados estables. Una ausencia no equivale a una baja."""
from contextvars import ContextVar
from datetime import datetime
import re
from urllib.parse import urljoin,urlsplit
import descubrir,estilos

seen_groups=ContextVar('seen_groups',default=None)


def setup(c):
    c.execute("""CREATE TABLE IF NOT EXISTS site_candidates(
        organization TEXT REFERENCES organizations(id),directory TEXT,url TEXT,anchor TEXT,
        seen TEXT,checked TEXT,state TEXT DEFAULT 'pending',PRIMARY KEY(organization,url))""")
    c.execute("""CREATE TABLE IF NOT EXISTS listing_members(
        url TEXT,scope TEXT,kind TEXT,entity_id TEXT,last_seen TEXT NOT NULL,missing_since TEXT,
        PRIMARY KEY(url,scope,kind,entity_id))""")


def reconcile(c,url,scope,kind,current,complete=True):
    from student import now,hold,record_source
    key=(url,scope,kind)
    before={r[0] for r in c.execute("""SELECT entity_id FROM listing_members
        WHERE url=? AND scope=? AND kind=? AND missing_since IS NULL""",key)}
    if not complete or not current or len(current)*10<len(before)*7:
        hold(c,kind,url,'listing_incomplete',dict(scope=scope))
        return
    when=now()
    for ident in current:
        table={'event':'events','organization':'organizations'}[kind]
        if c.execute(f"SELECT 1 FROM {table} WHERE id=?",(ident,)).fetchone():
            record_source(c,ident,url,url,kind)
        c.execute("""INSERT INTO listing_members VALUES(?,?,?,?,?,NULL)
            ON CONFLICT(url,scope,kind,entity_id) DO UPDATE SET last_seen=excluded.last_seen,missing_since=NULL""",
            (*key,ident,when))
        c.execute("""DELETE FROM review_queue WHERE source=? AND reason='listing_absence'
            AND json_extract(draft,'$.id')=? AND json_extract(draft,'$.scope')=?""",(url,ident,scope))
    for ident in before-current:
        c.execute("""UPDATE listing_members SET missing_since=? WHERE url=? AND scope=? AND kind=? AND entity_id=?""",
                  (when,*key,ident))
        c.execute('''UPDATE source_records SET missing_since=coalesce(missing_since,?)
                     WHERE external_id=? AND source_id IN (SELECT source_id FROM sources WHERE url=?)''',
                  (when,ident,url))
        table={'event':'events','organization':'organizations'}[kind]
        if c.execute(f"SELECT 1 FROM {table} WHERE id=? AND status='active'",(ident,)).fetchone():
            hold(c,kind,url,'listing_absence',dict(id=ident,scope=scope))


def directory(c,src,doc,parse):
    # Excluir resultados paginados, rotatorios o incompletos.
    if src['adapter'] not in {'esn','formula','uma','upm','ieee','uc3m','fib','etsiinf','etsisi','fdi','ceet','etsit','urjc','telecos','ub',*REGISTERS}:
        return parse(c,src,doc)
    members=set()
    token=seen_groups.set(members)
    try:parse(c,src,doc)
    finally:seen_groups.reset(token)
    reconcile(c,src.get('url',doc[0]),src['adapter'],'organization',members,not src.get('_partial'))


def formula_results(c,src,doc):
    """Una temporada sin día publicado no basta para decidir la caducidad."""
    from student import document,plain,supplement,hold
    url,text,soup=doc
    editions={int(a['href'][-4:]):a['href'] for a in soup.select('a[href]')
              if re.fullmatch('/edicion/20[0-9]{2}',a['href'])}
    if not editions:raise ValueError('Faltan ediciones')
    profiles={}
    for oid,link in c.execute("""SELECT o.id,json_extract(e.value_json,'$') FROM organizations o
        JOIN evidence e ON e.organization_id=o.id AND e.field_path='profile'
        WHERE o.kind='Formula Student' AND e.id=(SELECT max(id) FROM evidence
            WHERE organization_id=o.id AND field_path='profile')"""):
        profiles[link]=oid
    for year in sorted(editions,reverse=True)[:2]:
        target=urljoin(url,editions[year])
        page=document(target)
        if page[0]!=target:raise ValueError('Redirección de la edición')
        match=re.search(r'Estado Completada Fechas (\d\d/\d\d/20\d\d) [–-] (\d\d/\d\d/20\d\d)',page[1])
        if not match:continue
        a,b=[datetime.strptime(v,'%d/%m/%Y').date() for v in match.groups()]
        if b.year!=year or a>b or b>descubrir.today():continue
        for row in page[2].select('tr'):
            anchor=row.select_one('a[href^="/equipo/"]')
            if not anchor or not re.search(r'\bES$',plain(row)):continue
            profile=urljoin(target,anchor['href'])
            oid=profiles.get(profile)
            if not oid:continue
            team=c.execute('SELECT name,status_reason,last_activity_at FROM organizations WHERE id=?',(oid,)).fetchone()
            if estilos.norm(plain(anchor))!=estilos.norm(team[0]):
                hold(c,'organization',target,'team_identity',dict(id=oid))
                continue
            if team[2] and team[2]>=str(b):continue
            supplement(c,'organization',oid,(target,str(row),'tr a[href]'),'participation',profile,str(row))
            supplement(c,'organization',oid,page,'lastActivityAt',str(b),match[0])
            c.execute("""UPDATE organizations SET last_activity_at=?,activity_state='active',
                status='active',status_reason=NULL WHERE id=? AND (status='active' OR status_reason='no_activity')""",
                (str(b),oid))
        return
    raise ValueError('Sin edición completada con fecha')


def uma(c,src,doc):
    from student import plain,organization,supplement,hold
    url,text,soup=doc
    if 'Listado Asociaciones estudiantiles' not in text or estilos.host(url)!='www.uma.es':
        raise ValueError('Sin directorio UMA')
    count=0
    profiles={}
    for node in soup.select('#main_content .itemList li'):
        title=plain(node.find('h3') or node)
        if not re.fullmatch(r'ASOCIACI[ÓO]N .{2,145}',title,re.I):
            hold(c,'organization',url,'directory_card',dict(quote=title[:160]))
            continue
        name=re.sub(r'^ASOCIACI[ÓO]N ','',title,flags=re.I)
        # Una rama ya acreditada en la misma universidad conserva su perfil.
        found=[oid for oid,label in c.execute("""SELECT o.id,o.name FROM organizations o JOIN universities u
                ON o.university_id=u.id WHERE u.name IN ('UMA','Universidad de Málaga')""")
               if estilos.norm(label) in (estilos.norm(name),estilos.norm(title))]
        if len(found)>1:
            hold(c,'organization',url,'ambiguous_team',dict(quote=title))
            continue
        if found and c.execute("SELECT kind FROM organizations WHERE id=?",(found[0],)).fetchone()[0]=='Formula Student':
            ident=found[0]
            supplement(c,'organization',ident,doc,'directory',title,title)
            seen_groups.get().add(ident)
        else:
            ident=organization(c,doc,title,'Asociación estudiantil',title,'Universidad de Málaga','Málaga')
            supplement(c,'organization',ident,doc,'university','Universidad de Málaga','Universidad de Málaga')
        choices=[a for a in node.select('a[href]') if estilos.norm(plain(a))==estilos.norm(title)]
        anchor=choices[0] if len(choices)==1 else None
        if anchor:
            href=anchor['href']
            if href.startswith('http://'):href='https://'+href[7:]
            target=descubrir.public_url(href,url)
            if (target and estilos.host(target)==estilos.host(url) and
                    not urlsplit(target).query and re.fullmatch(
                        r'/(?:cms/base/redireccion_publica/base/basecontent/[0-9]+|asociaciones-de-estudiantes/info/[0-9]+/[a-zA-Z0-9_-]+)/?',
                        urlsplit(target).path)):
                profiles.setdefault(target,[]).append((ident,title,str(anchor)))
        count+=1
    if not count:raise ValueError('Directorio UMA sin fichas')
    from student import each
    rows=[]
    for target,members in profiles.items():
        if len(members)!=1:continue
        ident,title,anchor=members[0]
        if not c.execute("SELECT 1 FROM organizations WHERE id=? AND status='active'",(ident,)).fetchone():continue
        supplement(c,'organization',ident,(url,anchor,'li a[href]'),'directoryProfile',target,anchor)
        if c.execute("""SELECT 1 FROM monitored WHERE url=? AND kind='directory_profile'
                        AND datetime(last_ok)>=datetime('now','-7 days')""",(target,)).fetchone():continue
        if c.execute("""SELECT 1 FROM monitored WHERE url=? AND failures>0
                        AND datetime(last_attempt)>=datetime('now','-1 day')""",(target,)).fetchone():continue
        rows.append(dict(adapter='directory_profile',url=target,_channel=url,org=ident,title=title))
    each(c,rows[:40],directory_profile,nested=True)


def directory_profile(c,src,doc):
    """El título y el centro deben acreditar la misma entidad antes de recoger contactos."""
    from student import plain,supplement
    import charlas
    url,_,page=doc
    if estilos.host(url)!=estilos.host(src['_channel']):raise ValueError('Cambio de sitio del directorio')
    main=page.select_one('#main_content,main')
    if not main:return
    matches=[n for n in main.select('h1,h2,h3') if estilos.norm(plain(n))==estilos.norm(src['title'])]
    if len(matches)!=1:return
    supplement(c,'organization',src['org'],(url,str(matches[0]),None),'profileName',src['title'],str(matches[0]))
    anchors=[]
    for node in main.select('p,li'):
        if node.find_parent(['nav','aside','footer']) or not re.match(
                r'(?:web|sitio web|página web|instagram|twitter|x|redes sociales|github|linkedin)\s*:',plain(node),re.I):continue
        for a in node.select('a[href]'):
            if charlas.domain(re.sub('^http:', 'https:', a['href']))!=charlas.domain(url):anchors.append(a)
        if not node.select_one('a[href]') and re.match(r'^(?:web|sitio web|página web)\s*:',plain(node),re.I):
            raw=plain(node).split(':',1)[1].strip()
            if re.fullmatch(r'https://[a-zA-Z0-9.-]+(?:/[a-zA-Z0-9_.-]*)*/?',raw) and raw in str(node):
                from student import channel
                host=charlas.domain(raw)
                if host and host not in charlas.PLATFORMS|{charlas.domain(url)} and not host.endswith('.'+charlas.domain(url)):
                    channel(c,src['org'],raw,url)
                    supplement(c,'organization',src['org'],(url,str(node),None),'channel',raw,raw)
    charlas.links_in_card(c,src['org'],url,anchors)



REGISTERS={
    'eina':('ceeina.unizar.es','Consejo de Estudiantes de la EINA','tr td:nth-child(2) strong'),
    'ciencias_uz':('ciencias.unizar.es','Facultad de Ciencias','.field--name-body li:not(li li)'),
    'complutense':('www.ucm.es','Listado de asociaciones de Estudiantes UCM','.wg_txt strong'),
    'registro_upm':('www.upm.es','Universidad Politécnica de Madrid','.panel-heading li a[aria-controls]'),
}


def cards(adapter,nodes,soup):
    from student import plain
    for node in nodes:
        if adapter=='complutense':
            if node.find_previous_sibling('strong'):continue
            label=''.join(x.get_text() for x in node.parent.find_all('strong',recursive=False)).strip()
            if not label or label.startswith(('*','No figuran')):continue
            yield label,node.parent
        elif adapter=='registro_upm':
            body=soup.find(id=node['aria-controls'])
            if body and 'Centro:' in plain(body):yield plain(node),node
        elif adapter=='eina':
            yield plain(node),node.find_parent('tr')
        elif adapter=='ciencias_uz':
            if 'Asociaciones de estudiantes de la Facultad' in plain(node):
                for sub in node.select(':scope > ul > li'):
                    label=sub.find('strong')
                    if label:yield plain(label).rstrip(':'),sub
            elif 'Asociación' in plain(node) and '(' in plain(node):
                label=re.match(r'(.{2,25} \(Asociación [^)]+\))',plain(node))
                if label:yield label[1],node


def site_hint(c,org,directory,anchor):
    """Solo en el campo web de una asociación. Un dominio sin esquema aún no es un canal."""
    from student import now
    import charlas,campus_sources
    raw=anchor['href'].strip().removeprefix('//')
    if not re.fullmatch(r'(?:[a-z0-9][a-z0-9-]*\.)+(?:es|org|io|net|com|edu|cat|gal|eus|dev|tech|eu)(?:/[\w./-]*)?',raw,re.I):return
    site='https://'+raw
    host=charlas.domain(site)
    if (not host or host in charlas.PLATFORMS or campus_sources.institutional(site,directory)
            or not campus_sources.within(site,site) or host in {'facebook.com','twitter.com','x.com',
            'github.com','t.me','linktr.ee','linkedin.com','instagram.com','youtube.com'}):return
    c.execute("""INSERT INTO site_candidates(organization,directory,url,anchor,seen)
        VALUES(?,?,?,?,?) ON CONFLICT(organization,url) DO UPDATE SET
        directory=excluded.directory,anchor=excluded.anchor,seen=excluded.seen""",
        (org,directory,site,str(anchor),now()))


def verify_sites(c,limit=20):
    """Exigir que la propia portada identifique al club del directorio antes de seguir enlaces."""
    from student import each,channel,supplement,plain,reviewed,now
    import campus_sources
    due=c.execute("""SELECT p.*,o.name FROM site_candidates p JOIN organizations o ON p.organization=o.id
        WHERE datetime(p.seen)>datetime('now','-7 days') AND o.status='active'
        AND (p.checked IS NULL OR datetime(p.checked)<datetime('now','-7 days'))
        AND NOT EXISTS (SELECT 1 FROM organization_channels ch WHERE ch.organization_id=o.id
                       AND ch.enabled AND ch.kind='website' AND ch.verified_at IS NOT NULL)
        AND NOT EXISTS (SELECT 1 FROM site_candidates s WHERE s.url=p.url AND s.organization<>o.id)
        ORDER BY p.checked IS NOT NULL,p.checked,p.url LIMIT 250""").fetchall()
    # Dar preferencia a clubes técnicos sin agotar el turno de los demás.
    due.sort(key=lambda r:(bool(r['checked']),not campus_sources.TECH_GROUP.search(r['name'])))
    batch=[]
    for row in due:
        if len(batch)>=limit:break
        if reviewed(c,'organization',row['organization']):continue
        batch.append(dict(row,adapter='site_candidate'))
        c.execute("UPDATE site_candidates SET checked=?,state='unverified' WHERE organization=? AND url=?",
                  (now(),row['organization'],row['url']))
    def verify(c,src,doc):
        url,text,page=doc
        moved=not campus_sources.within(src['url'],url)
        if moved:
            # Solo una portada propia y corroborada puede sustituir al sitio anunciado.
            if (urlsplit(url).path not in ('','/') or urlsplit(url).query or
                not url.startswith('https://') or not campus_sources.within(url,url)
                or campus_sources.institutional(url,src['directory'])
                or estilos.host(url).removeprefix('www.') in {'github.com','facebook.com','instagram.com','linkedin.com'}
                or len(estilos.norm(src['name']))<8):return
        if re.search(r'domain (?:is )?for sale|dominio en venta|buy this domain',text,re.I):return
        label=src['name']
        variants=[label,re.sub(r'^asociaci[oó]n (?:de )?(?:estudiantes )?','',label,flags=re.I)]
        # Nombre completo tras el artículo o sigla inicial inequívoca en el dominio.
        variants+= [re.sub(r'^(?:el|la|los|las) ','',label,flags=re.I)]
        slug=estilos.norm(estilos.host(url).removeprefix('www.').split('.')[0])
        code=label.partition(' ')[0]
        if (re.fullmatch(r'[A-Z0-9]{4,10}',code) and
                slug in {estilos.norm(code),'asociacion'+estilos.norm(code),'club'+estilos.norm(code)}
                and estilos.norm(code) not in {'club','rama','grupo','tuna','cine','asociacion'}):
            variants+=[code,'Asociación '+code]
        if not moved:variants+=re.findall(r'\(([A-Z]{4,12})\)',label)
        keys={estilos.norm(v) for v in variants if len(estilos.norm(v))>=4}
        keys-={'club','asociacion','estudiantes','alumnos','deportes','teatro','universidad'}
        for h in page.select('title,h1,h2')[:6]:
            title=plain(h)
            if not title or title not in text:continue
            if not keys.intersection(estilos.norm(t) for t in re.split(r'\s+[-–—|·:]\s+',title)):continue
            oid=src['organization']
            channel(c,oid,url,src['directory'])
            supplement(c,'organization',oid,(src['directory'],src['anchor'],None),'channel',src['url'],src['anchor'])
            supplement(c,'organization',oid,doc,'website',url,title)
            c.execute("UPDATE organizations SET website=coalesce(website,?) WHERE id=?",(url,oid))
            c.execute("UPDATE site_candidates SET state='verified' WHERE organization=? AND url=?",(oid,src['url']))
            return
    if batch:each(c,batch,verify)


def registry(c,src,doc):
    """Contrastar el censo central con los perfiles de escuela sin cambiar su canal."""
    from student import organization,hold,university,supplement
    from campus_sources import websites
    url,text,soup=doc
    kind=src['adapter']
    domain,header,selector=REGISTERS[kind]
    if estilos.host(url)!=domain or header not in text:raise ValueError('Registro estudiantil sin identificar')
    uid=university(c,src['university'])
    index={}
    def variants(name):
        for value in (name,name.split(' (')[0],re.sub(r'^club ','',name,flags=re.I)):
            yield estilos.norm(value)
    def remember(ident,name):
        for token in variants(name):index.setdefault(token,set()).add(ident)
    for row in c.execute('SELECT id,name FROM organizations WHERE university_id=?',(uid,)):remember(*row)
    count=0
    for name,node in cards(kind,soup.select(selector),soup):
        quote=name if name in text else ' '.join(node.stripped_strings)
        if not 2<=len(name)<=170 or quote not in text or estilos.norm(name)!=estilos.norm(quote):
            hold(c,'organization',url,'directory_card',dict(quote=name[:170]))
            continue
        matches=set().union(*(index.get(v,set()) for v in variants(name)))
        if matches:
            if len(matches)>1:
                hold(c,'organization',url,'ambiguous_team',dict(quote=name))
                continue
            ident=next(iter(matches))
            seen_groups.get().add(ident)
            supplement(c,'organization',ident,doc,'directory',name,quote)
        else:
            links=list(websites(node.select('a[href]'),url)) if kind=='eina' else []
            ident=organization(c,doc,name,'Asociación estudiantil',quote,src['university'],src.get('city'),links)
            remember(ident,name)
        if kind in ('complutense','registro_upm'):
            import charlas
            anchors=[]
            if kind=='registro_upm':
                for p in soup.find(id=node['aria-controls']).select('p'):
                    if p.strong and estilos.norm(p.strong.get_text())=='web':
                        anchors.extend(p.select('a[href]'))
            else:
                # El siguiente encabezado abre otra asociación, incluso si la actual no tiene contacto.
                for part in node.find_next_siblings(limit=5):
                    if part.find('strong') or part.name in ('h1','h2','h3','h4'):break
                    if part.name in ('p','ul') and not part.find('strong'):
                        anchors.extend(part.select('a[href]'))
                        if part.name=='ul':break
            if kind=='registro_upm':
                for anchor in anchors:site_hint(c,ident,url,anchor)
            charlas.links_in_card(c,ident,url,anchors)
        count+=1
    if not count:raise ValueError('Registro sin fichas reconocibles')


def consolidate(c):
    """Una misma web, campus y marca. Mantener el historial de los alias."""
    from student import hold,reviewed,supplement,channel
    from collections import defaultdict
    from student import university
    for uid,name in c.execute("SELECT id,name FROM universities").fetchall():
        canonical=university(c,name)
        if canonical!=uid:
            c.execute("UPDATE organizations SET university_id=? WHERE university_id=?",(canonical,uid))
    for ident,name,source in c.execute("SELECT id,name,source_url FROM organizations WHERE status='active' AND lower(name) LIKE '%alumni%'").fetchall():
        if re.search(r'alumni\b',name,re.I) and not reviewed(c,'organization',ident):
            hold(c,'organization',source,'outside_tech',dict(id=ident,name=name))
            c.execute("UPDATE organizations SET status='quarantine',status_reason='outside_tech' WHERE id=?",(ident,))
    groups=defaultdict(list)
    for row in c.execute("""SELECT o.id,o.name,o.university_id,o.municipality_id,m.name city,ch.url,
             o.source_url,(SELECT count(*) FROM events e WHERE e.organization_id=o.id) uses
             FROM organizations o JOIN organization_channels ch ON ch.organization_id=o.id
             LEFT JOIN municipalities m ON m.id=o.municipality_id
             WHERE o.status='active' AND ch.kind='website' AND ch.enabled AND ch.verified_at IS NOT NULL
             ORDER BY uses DESC,o.rowid"""):
        groups[row['url']].append(row)
    for url,rows in groups.items():
        if len(rows)<2:continue
        def aliases(row):
            short=row['name'].split(' (')[0].replace('@','at')
            key=estilos.norm(short)
            city=estilos.norm(row['city'] or '')
            values={key,key.removesuffix(city)}
            if re.match(r'^[A-Z]{4,8} · Universidad ',short):
                values.add(estilos.norm(short.split(' · ')[0]))
            return values-{''}
        a,b=rows[:2]
        same=aliases(a)&aliases(b)
        if (len(rows)!=2 or not a['university_id'] or not a['municipality_id'] or
                a['university_id']!=b['university_id'] or a['municipality_id']!=b['municipality_id']
                or not any(len(k)>=4 for k in same) or b['uses'] or reviewed(c,'organization',b['id'])):
            hold(c,'organization',url,'shared_website',dict(ids=sorted(r['id']for r in rows)))
            continue
        if not c.execute("SELECT 1 FROM organizations WHERE id=? AND status='active'",(a['id'],)).fetchone():continue
        ref=c.execute("""SELECT e.source_url,d.body,e.quote FROM evidence e JOIN documents d ON e.document_sha256=d.digest
            WHERE e.organization_id=? AND e.field_path='name' AND e.quote IS NOT NULL
            ORDER BY e.id DESC LIMIT 1""",(b['id'],)).fetchone()
        if not ref:continue
        supplement(c,'organization',a['id'],(ref[0],ref[1],None),'directoryAlias',b['name'],ref[2])
        for link,source,kind in c.execute("SELECT url,source_url,adapter FROM organization_channels WHERE organization_id=? AND enabled",(b['id'],)).fetchall():
            channel(c,a['id'],link,source,kind)
        c.execute("UPDATE organizations SET status='archived',status_reason='directory_alias' WHERE id=?",(b['id'],))
