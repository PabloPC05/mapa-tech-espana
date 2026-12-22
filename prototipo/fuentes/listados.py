"""Observaciones de listados estables. Una ausencia no equivale a una baja."""
from contextvars import ContextVar
from datetime import datetime
import re
from urllib.parse import urljoin
import descubrir,estilos

seen_groups=ContextVar('seen_groups',default=None)


def setup(c):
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
    if src['adapter'] not in {'formula','uma','upm','ieee','uc3m','fib','etsiinf','etsisi','fdi','ceet'}:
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
        count+=1
    if not count:raise ValueError('Directorio UMA sin fichas')
