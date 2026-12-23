"""Encontrar agendas desde el censo que acredita a cada asociación."""
import re
from urllib.parse import urlsplit,urldefrag

import charlas,descubrir,rastreo

HEADING=re.compile(r'(?:(?:pr[oó]ximos?|nuevas?|propers?) )?(?:agenda|eventos?(?: y talleres)?|actividades|events?|activitats|esdeveniments|calendari[oa]|charlas|xerrades|ekitaldiak|encontros|seminaris|seminarios|hitzaldiak|trobades|agenda (?:de |d[’\x27])?(?:actividades|activitats|actos|eventos|eventos y noticias)|actividades para (?:futuros? )?estudiantes?)',re.I)
MORE=re.compile(
    r'(?:(?:ver|mostrar|consultar|veure|mirar|ikus[i]?) (?:más |més )?)?(?:(?:todos los |tots els )?(?:eventos|esdeveniments)|'
    r'(?:todas las |totes les )?(?:actividades|activitats)|(?:la )?(?:agenda|axenda)(?: completa)?(?: ver todas las actividades)?)|'
    r'agenda[.] conoce los eventos de tu universidad',re.I)
MEDIA=re.compile(r'\.(?:pdf|zip|jpe?g|png|svg|webp|ics|docx?)$',re.I)


def setup(c):
    c.execute("""CREATE TABLE IF NOT EXISTS discovered_agendas(
        directory TEXT NOT NULL, url TEXT NOT NULL, anchor TEXT NOT NULL, seen TEXT NOT NULL,
        PRIMARY KEY(directory,url))""")


def discover(c,src,doc):
    """Solo portadas enlazadas desde un directorio identificado y en su mismo sitio."""
    import campus_sources,listados
    from student import plain,now
    if src['adapter'] not in {*campus_sources.FACULTIES,*listados.REGISTERS,'council','uc3m','uma','upm','campus_index'}:return
    url,_,page=doc
    if not page or charlas.domain(url)!=charlas.domain(src.get('url',url)):return
    found=set()
    for a in page.select('a[href]'):
        label=plain(a)
        if not (HEADING.fullmatch(label) or MORE.fullmatch(label)):continue
        link=descubrir.public_url(a['href'],url)
        if not link:continue
        link=urldefrag(link)[0]
        path=urlsplit(link).path
        domain=charlas.domain(url)
        # Una portada de universidad puede enlazar a su subdominio de agenda.
        dedicated=(src['adapter']=='campus_index' and re.fullmatch(r'[a-z0-9-]+[.](?:es|cat|edu|gal|eus)',domain)
                   and domain not in {'edu.es','com.es','gob.es','nom.es','org.es'}
                   and charlas.domain(link) in {prefix+'.'+domain for prefix in ('agenda','axenda','events','eventos')})
        if (link.rstrip('/')==url.rstrip('/') or MEDIA.search(path) or urlsplit(link).query
                or (not dedicated and (not path.strip('/') or charlas.domain(link)!=domain))):continue
        c.execute('INSERT OR REPLACE INTO discovered_agendas VALUES(?,?,?,?)',(src.get('url',url),link,str(a),now()))
        found.add(link)
        if len(found)==2:return


def scan(c,config):
    from student import each,plain
    import symposium,secciones
    roots={s['url'] for group in ('directories','watch') for s in config.get(group,[]) if s.get('adapter')!='oncef'}
    configured={s['url'] for s in config['watch']}
    sources={}
    for root,url in c.execute("""SELECT directory,url FROM discovered_agendas
            WHERE datetime(seen)>datetime('now','-15 days') ORDER BY url,directory"""):
        if root in roots and url not in configured and not url.endswith('/sitemap.xml'):
            sources.setdefault(url,dict(url=url,_channel=root,adapter='discovered_index'))

    def parse(c,src,doc):
        url,_,page=doc
        if not page or charlas.domain(src.get('url',url))!=charlas.domain(url):raise ValueError('Agenda fuera de ámbito')
        sections=secciones.sections(page,url)
        if sections:each(c,sections,secciones.details,nested=True)
        categories={s['url'] for s in sections}
        pending={}
        # Un calendario puede hidratar las fichas mediante JSON-LD sin enlaces visibles.
        # Son pistas de navegación. La acreditación se vuelve a exigir en el destino.
        today=str(descubrir.today())
        for row,raw in symposium.listing_events(page,url):
            link=row['url']
            parts=urlsplit(link)
            if (parts.scheme!='https' or charlas.domain(link)!=charlas.domain(url) or
                    link.rstrip('/')==url.rstrip('/') or parts.fragment or not parts.path.strip('/') or
                    MEDIA.search(parts.path) or len(link)>500):continue
            start=descubrir.iso_day(row.get('startDate'))
            end=descubrir.iso_day(row.get('endDate')) or start
            if not start or not end or end<today or start>end:continue
            name=str(row.get('name') or '')[:220]
            topic=parts.path.replace('-',' ')+' '+name
            score=-int(bool(charlas.AI.search(topic)))-int(bool(charlas.TALK.search(topic)))
            if score==0 and not (charlas.navigation(link,name) or symposium.TOPIC.search(topic)
                    or symposium.STUDENT_TITLE.search(name)):continue
            pending[link]=(score,dict(id=src['url'],url=link,adapter='discovered_detail',
                                     _upcoming=start,anchor=raw,structured=True))
        for a in page.select('a[href]'):
            if a.find_parent(['nav','aside','footer','header']):continue
            link=descubrir.public_url(a['href'],url)
            if not link or link in categories or link in pending:continue
            if re.search(r'(?:^|&)(?:ical|outlook-ical|icalendar|ical_feed|export|add-to-calendar)=',urlsplit(link).query,re.I):continue
            link=urldefrag(link)[0]
            path=urlsplit(link).path
            if (not path.strip('/') or MEDIA.search(path) or charlas.domain(link)!=charlas.domain(url)
                    or link.rstrip('/') in (url.rstrip('/'),src['_channel'].rstrip('/'))):continue
            if re.fullmatch(r'/(?:event_detail/)?\d+/(?:tickets|registration)\.html',path):continue
            label=plain(a)
            if not charlas.navigation(link,label) or HEADING.fullmatch(label):continue
            if re.search(r'/(?:category|tag|etiqueta|page|categoria|archive)/',path,re.I):continue
            topic=path.replace('-',' ')+' '+label
            score=-int(bool(charlas.AI.search(topic)))-int(bool(charlas.TALK.search(topic)))
            pending[link]=(score,dict(id=src['url'],url=link,adapter='discovered_detail',anchor=str(a)))
        def detail(c,child,doc):
            if doc[0]!=child['url'] and not symposium.same_detail(child['url'],doc[0]):raise ValueError('Cambio de destino')
            if not doc[2].select_one('script[type="application/ld+json"]'):return
            # La sede universitaria no acredita por sí sola el público.
            if not any('"Event"' in str(el) for el in doc[2].select('script[type="application/ld+json"]')):return
            symposium.detail(c,child,doc)
            from student import supplement
            for (ident,) in c.execute("SELECT id FROM events WHERE source_url=? AND status='active'",(doc[0],)):
                selector='JSON-LD Event' if child.get('structured') else None
                supplement(c,'event',ident,(url,child['anchor'],selector),'listing',child['url'],child['anchor'])
        # La agenda embebida y los enlaces visibles tienen turnos independientes.
        embedded={k:v for k,v in pending.items() if v[1].get('_upcoming')}
        visible={k:v for k,v in pending.items() if k not in embedded}
        batch=rastreo.batch(c,{url:embedded},limit=3) if embedded else []
        batch+=rastreo.batch(c,{url:visible},limit=4)
        each(c,batch,detail,nested=True)
    each(c,list(sources.values()),parse)


def feed_links(c,src,doc):
    """Descubrir exportaciones enlazadas, sin construir rutas de API por conjetura."""
    import campus_sources
    from student import channel,supplement,now
    url,_,page=doc
    home=src.get('_channel') or src['url']
    host=charlas.domain(home)
    if (src.get('x_signal') or src.get('kind')!='website' or not page or not host
            or charlas.domain(url)!=host or host in charlas.PLATFORMS
            or campus_sources.institutional(home,src.get('source_url'))):return
    prefix=urlsplit(home).path.rstrip('/')+'/'
    if not (urlsplit(url).path+'/').startswith(prefix):return
    seen=set()
    for a in page.select('a[href],link[rel~=alternate][href],link[type="text/calendar"][href]'):
        href=a['href'].strip()
        if href.startswith('webcal://'):href='https://'+href[9:]
        target=descubrir.public_url(href,url)
        if not target or charlas.domain(target)!=host:continue
        parsed=urlsplit(target)
        if parsed.fragment or not parsed.path.startswith(prefix):continue
        if a.name=='link' and a.get('type') in ('application/rss+xml','application/atom+xml') and not parsed.query:
            if 'comments' in parsed.path or 'rss' in seen:continue
            kind='rss'
        elif ((parsed.path.lower().endswith('.ics') and not parsed.query)
              or parsed.query=='ical=1' and parsed.path.rstrip('/')==urlsplit(url).path.rstrip('/')):
            kind='ical'
            if kind in seen:continue
            channel(c,src['organization_id'],target,url,adapter=kind)
        else:continue
        seen.add(kind)
        c.execute('INSERT OR REPLACE INTO talk_links VALUES(?,?,?,?,?)',(src['id'],target,url,kind,now()))
        supplement(c,'organization',src['organization_id'],(url,str(a),None),'calendar',target,str(a))


def due_feeds(c,limit=8):
    """Entre barridos, repartir el cupo entre los canales acreditados más atrasados."""
    return dict(c.execute("""WITH candidates(channel,feed) AS (
          SELECT id,url FROM organization_channels WHERE adapter='ical'
          UNION SELECT channel,url FROM talk_links WHERE kind='rss'
            AND datetime(observed)>datetime('now','-7 days'))
        SELECT d.channel,d.feed FROM candidates d
          JOIN organization_channels ch ON d.channel=ch.id
          JOIN organizations o ON o.id=ch.organization_id
          LEFT JOIN monitored m ON d.feed=m.url
        WHERE o.status='active' AND ch.enabled AND ch.verified_at IS NOT NULL
          AND (m.last_attempt IS NULL OR datetime(m.last_attempt)<=datetime('now',CASE
              WHEN m.failures>=2 THEN '-48 hours'
              WHEN m.failures=1 THEN '-12 hours' ELSE '-3 hours' END))
        ORDER BY datetime(m.last_attempt),d.feed LIMIT ?""",(limit,)))


def feed_items(raw):
    """Limitar Atom al enlace HTML de cada entrada. Nunca seguir enlaces de edición o paginación."""
    import panorama
    from defusedxml import ElementTree
    from xml.etree.ElementTree import Element,SubElement
    tree=ElementTree.fromstring(raw)
    atom='{http://www.w3.org/2005/Atom}'
    if tree.tag!=atom+'feed':return panorama.rss_items(raw)
    result=[]
    for entry in tree.findall(atom+'entry')[:60]:
        urls={node.get('href') for node in entry.findall(atom+'link') if node.get('rel','alternate')=='alternate'
              and node.get('type','text/html')=='text/html' and node.get('href')}
        if len(urls)!=1:continue
        item=Element('item')
        SubElement(item,'link').text=urls.pop()
        SubElement(item,'title').text=entry.findtext(atom+'title')
        SubElement(item,'description').text=entry.findtext(atom+'summary') or entry.findtext(atom+'content')
        SubElement(item,'pubDate').text=entry.findtext(atom+'published')
        SubElement(item,'{http://purl.org/dc/elements/1.1/}creator').text=entry.findtext(atom+'author/'+atom+'name')
        result.append(item)
    return result


def feeds(c,sources,queue,*,due=None):
    """Un titular RSS sirve para encontrar una ficha. Su publicación no fecha el acto."""
    import panorama
    from student import each
    by_id={s['id']:s for s in sources}
    selected={}
    for channel,feed in c.execute("""SELECT channel,url FROM talk_links WHERE kind='rss'
            AND datetime(observed)>datetime('now','-7 days') ORDER BY observed DESC,url"""):
        if channel in by_id and (due is None or due.get(channel)==feed):
            selected.setdefault(channel,dict(url=feed,adapter='rss',owner=channel))
    def parse(c,src,doc):
        home=by_id[src['owner']]
        if charlas.domain(home['url'])!=charlas.domain(doc[0]):raise ValueError('RSS de otro dominio')
        prefix=urlsplit(home['url']).path.rstrip('/')+'/'
        for node in feed_items(doc[1]):
            publication(c,home,doc,node)
            title=node.findtext('title') or ''
            target=descubrir.public_url(node.findtext('link'),doc[0])
            if not target or charlas.domain(target)!=charlas.domain(doc[0]):continue
            if not urlsplit(target).path.startswith(prefix):continue
            summary=node.findtext('description') or ''
            hint=charlas.navigation(target,title)
            if not hint and summary:
                from bs4 import BeautifulSoup
                summary=' '.join(BeautifulSoup(summary[:3000],'html.parser').stripped_strings)
                hint=charlas.TALK.search(summary) and charlas.AI.search(summary)
            if hint:
                queue(dict(home,_listing=doc[0]),target)
    each(c,list(selected.values()),parse)


def publication(c,home,doc,node):
    """Actividad editorial acreditada. No equivale a haber celebrado un evento."""
    from email.utils import parsedate_to_datetime
    from zoneinfo import ZoneInfo
    from student import supplement
    import estilos
    title=node.findtext('title') or ''
    author=node.findtext('{http://purl.org/dc/elements/1.1/}creator') or ''
    source=descubrir.public_url(node.findtext('link'),doc[0])
    stamp=node.findtext('pubDate') or ''
    if (not source or charlas.domain(source)!=charlas.domain(home['url'])
            or len(estilos.norm(author))<4 or estilos.norm(author)!=estilos.norm(home['name'])
            or not charlas.navigation(source,title)):return
    if not urlsplit(source).path.startswith(urlsplit(home['url']).path.rstrip('/')+'/'):return
    try:
        from datetime import datetime
        posted=datetime.fromisoformat(stamp.replace('Z','+00:00')) if stamp[:4].isdigit() else parsedate_to_datetime(stamp)
        if not posted.tzinfo:return
        day=posted.astimezone(ZoneInfo('Europe/Madrid')).date()
    except (ValueError,TypeError,OverflowError):return
    if not 0<(descubrir.today()-day).days<=365:return
    org=home['organization_id']
    last=c.execute("SELECT last_activity_at FROM organizations WHERE id=? AND status='active'",(org,)).fetchone()
    if not last or last[0] and last[0]>=str(day):return
    raw=doc[1].decode('utf-8','replace') if isinstance(doc[1],bytes) else doc[1]
    if not all(x in raw for x in (author,stamp,source,title)):return
    for field,value,quote in [('lastActivityAt',str(day),stamp),('publication',source,source),
                              ('publicationAuthor',author,author),('publicationTitle',title,title)]:
        supplement(c,'organization',org,(doc[0],raw,None),field,value,quote)
    c.execute("UPDATE organizations SET last_activity_at=?,activity_state='active' WHERE id=?",(str(day),org))


def credit(c,doc):
    """El bloque Organiza de una ficha puede identificar un canal de club ya acreditado."""
    from student import plain,destination,hold,supplement
    if not doc or not doc[2]:return
    url,_,page=doc
    if not re.search(r'\b(?:organiza|organitza|organised by|organized by)\b',doc[1],re.I):return
    rows=[row for row in c.execute("""SELECT id,source_url,organization_id FROM events WHERE status='active'
             AND NOT EXISTS(SELECT 1 FROM approved_sources p WHERE p.kind='event' AND p.entity_id=events.id)""")
          if destination(row[1])==destination(url)]
    if len(rows)!=1:return
    links={}
    for label in page.select('p,h2,h3,h4,h5,strong,span'):
        if not re.fullmatch(r'(?:organiza|organitza|organised by|organized by)\s*:?',plain(label),re.I):continue
        logos=label.find_next_sibling()
        if not logos or len(plain(logos))>180 or logos.find(['h2','h3','h4']):continue
        for anchor in ([logos] if logos.name=='a' else logos.select('a[href]')):
            target=descubrir.public_url(anchor.get('href'),url)
            if not target:continue
            links[destination(target)]=str(label)+str(logos)
    if not links:return
    owners={}
    for org,link in c.execute("""SELECT ch.organization_id,ch.url FROM organization_channels ch
              JOIN organizations o ON ch.organization_id=o.id WHERE o.status='active'
              AND ch.kind='website' AND ch.enabled AND ch.verified_at IS NOT NULL"""):
        if destination(link) in links:owners[org]=links[destination(link)]
    if not owners:return
    event,_,known=rows[0]
    if len(owners)>1 or known and known not in owners:
        hold(c,'event',url,'ambiguous_organizer',dict(organizations=sorted(owners)))
        return
    org,quote=next(iter(owners.items()))
    supplement(c,'event',event,(url,quote,'Organiza + a[href]'),'organizationId',org,quote)
    c.execute("UPDATE events SET organization_id=? WHERE id=? AND organization_id IS NULL",(org,event))
