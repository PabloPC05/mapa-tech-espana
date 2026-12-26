"""Capítulos locales. Solo el índice de la red acredita la pertenencia al programa."""
from datetime import date, datetime, timedelta, timezone
from urllib.parse import urljoin, urlsplit
import json
import os
import re

import comunidades_locales as local
import canales
import convocatoria
import descubrir
import estilos
import geografia
import student
import turnos
from event_schema import COMMUNITY as KIND, activity_cutoff as cutoff, review_cutoff, CB_INDEX

CLOSED = re.compile(r"\b(?:cancel(?:ad[oa]|led|ed)|aplazad[oa]|postponed|suspendid[oa]|"
                    r"privad[oa]|private|intern[oa]|solo (?:socios|miembros)|por invitaci[oó]n|"
                    r"invitation only|organizer['’]s|organizers only|members only|online only)\b", re.I)
COMMERCIAL = re.compile(r'\b(?:academy|academia|coworking|ayuntamiento|universi\w*|campus|'
                        r'networking comercial|consultora|empresa|escuela|S\.?L\.?U?|S\.?A)\b', re.I)


def enabled():
    return os.getenv('OSIX_COMUNIDADES') != '0'


def city_of(label):
    key = estilos.norm((label or '').split(',')[0])
    # Variantes del nomenclátor presentes en los índices internacionales.
    return geografia.CITY_KEYS.get(key) or {'mahon':'Maó', 'norddepalmadistrict':'Palma'}.get(key)


def municipality(c, city):
    # La capa cartográfica usa nombres castellanos para algunos códigos INE.
    official = next((name for name, alias in geografia._NAMES.items() if alias == city), city)
    return student.town(c, official)


def evidence(source, selector, **record):
    # Guardar solo la tarjeta o campos pertinentes, nunca las listas de miembros.
    return source, json.dumps(record, ensure_ascii=False, sort_keys=True), selector


def admit(c, name, city, website, doc, day, *, event=None):
    """El lector acredita identidad, apertura y actividad propia en la misma ficha.

    Una fecha futura solo cuenta si la convocatoria se guarda en la agenda.
    Las visitas, las reuniones privadas y las meras menciones no renuevan el plazo.
    """
    today = str(descubrir.today())
    mid = municipality(c, city)
    if (not mid or not name or len(name)>170 or COMMERCIAL.search(name)
            or not day or date.fromisoformat(day).isoformat() <= cutoff(today)
            or (day > today and not event)):
        return
    if event and (event.get('modality') != 'presencial' or not event.get('city')
                  or not municipality(c,event['city']) or event['start'] != day
                  or event['end'] < today or CLOSED.search(event['name'])):
        return
    if website:estilos.host(website)
    if not isinstance(doc[2],str) or not doc[2] or not doc[1]:
        raise ValueError('Falta la ficha estructurada de la actividad')
    ident = student.key(KIND, estilos.norm(name), mid)
    registered = local.indexed(c,name,mid,website)
    if registered:ident = registered
    for old in c.execute('SELECT * FROM organizations WHERE municipality_id=? OR website=? OR id=?', (mid,website,ident)):
        same = old['municipality_id']==mid and estilos.norm(old['name'])==estilos.norm(name)
        shared = website and old['website'] and canales.canonical(website)==canales.canonical(old['website'])
        if old['id']!=ident and not same and not shared:continue
        if old['id']==registered and old['source_url']==CB_INDEX and (
                old['status']=='active' or old['status_reason'] in local.RETIRED):
            break
        if old['kind']!=KIND or old['university_id'] or old['municipality_id']!=mid or not same:
            student.hold(c,'organization',doc[0],'community_conflict',dict(name=name,city=city))
            return
        if old['status']!='active' and old['status_reason'] not in local.RETIRED:return
        ident = old['id']
        break
    if event:
        other = c.execute("""SELECT organization_id FROM events WHERE status='active'
            AND (source_url=? OR json_extract(payload,'$.sourceId')=?)""",
            (event['url'],event['sourceId'])).fetchone()
        if other and other['organization_id']!=ident:
            student.hold(c,'event',event['url'],'community_conflict',dict(name=event['name'],city=city))
            return
    c.execute("""INSERT INTO organizations(id,name,kind,municipality_id,source_url,website,activity_state)
        VALUES(?,?,?,?,?,?,'active') ON CONFLICT(id) DO UPDATE SET activity_state='active',
        website=coalesce(organizations.website,excluded.website)""",(ident,name,KIND,mid,doc[0],website))
    if registered:
        c.execute('''UPDATE organizations SET name=?,website=coalesce(?,website),municipality_id=?,source_url=?
                     WHERE id=? AND source_url=?''',(name,website,mid,doc[0],ident,CB_INDEX))
        c.execute('DELETE FROM cb_registry WHERE organization_id=? AND city!=?',(ident,city))
    fields = dict(eligibility=KIND,name=name,city=city)
    revision = student.verify(c,'organization',ident,doc,{k:(v,doc[1]) for k,v in fields.items()})
    activity = student.proof(c,'organization',ident,doc,'activityDate',day,doc[1])
    c.execute('INSERT OR IGNORE INTO revision_evidence VALUES(?,?)',(revision,activity))
    if not event:
        past = student.proof(c,'organization',ident,doc,'pastActivityDate',day,doc[1])
        c.execute('INSERT OR IGNORE INTO revision_evidence VALUES(?,?)',(revision,past))
        c.execute("""UPDATE organizations SET last_activity_at=?
            WHERE id=? AND coalesce(last_activity_at,'')<?""",(day,ident,day))
    else:
        event.update(organizer=name,kind=KIND)
        c.execute("""UPDATE events SET status='active',status_reason=NULL WHERE organization_id=?
            AND status='quarantine' AND status_reason='community_unverified'
            AND json_extract(payload,'$.sourceId')=? AND source_url=?""",(ident,event['sourceId'],event['url']))
        eid = canales.save(c,dict(organization_id=ident),event,doc)
        if eid:
            c.execute('UPDATE events SET municipality_id=? WHERE id=?',(municipality(c,event['city']),eid))
    return ident


def expire(c, today):
    """Una revisión del registro acredita vigencia sin inventar una reunión."""
    c.execute("""UPDATE organizations SET status='archived',activity_state='dormant',
        status_reason=CASE WHEN r.misses>=2 THEN r.reason ELSE 'cb_stale' END
        FROM cb_registry r WHERE organizations.id=r.organization_id AND kind=? AND status='active'
        AND (r.misses>=2 OR r.reviewed<?)
        AND ((r.misses>=2 AND organizations.source_url=?) OR coalesce(last_activity_at,'')<=?)
        AND NOT EXISTS(SELECT 1 FROM events WHERE organization_id=organizations.id
            AND status='active' AND state='confirmed' AND modality='presencial' AND end>=?)""",
        (KIND,review_cutoff(today),CB_INDEX,cutoff(today),today))
    c.execute("""UPDATE organizations SET status='archived',status_reason='no_activity',activity_state='dormant'
        WHERE kind=? AND status='active' AND coalesce(last_activity_at,'')<=?
        AND NOT EXISTS(SELECT 1 FROM cb_registry WHERE organization_id=organizations.id)
        AND NOT EXISTS(SELECT 1 FROM events WHERE organization_id=organizations.id
            AND status='active' AND state='confirmed' AND modality='presencial' AND end>=?)""",
        (KIND,cutoff(today),today))


def enqueue(c, adapter, url, **context):
    c.execute("""INSERT INTO community_pages VALUES(?,?,?,?) ON CONFLICT(url) DO UPDATE SET
        context=excluded.context,seen=excluded.seen""",
        (url,adapter,json.dumps(context,ensure_ascii=False),student.now()))


def gdg_index(c, rows):
    for row in rows:
        url = row.get('url','')
        if (row.get('country')=='Spain' and re.fullmatch(r'https://gdg\.community\.dev/gdg-(?!on-campus-)[a-z0-9-]+/',url)
                and (city:=city_of(row.get('city','')))):
            enqueue(c,'gdg_city',url,city=city)


def bevy(soup):
    return json.loads(soup.find('script',id='__NEXT_DATA__').string)['props']['pageProps']


def gdg_city(c, src, doc):
    url,_,soup = doc
    p = bevy(soup)
    group = p['chapterData']
    name = group['title']
    if (group['url']!=url or group['country']!='ES' or not group['is_active'] or group['is_hidden']
            or group['membership_option']!='OPEN' or not group['allows_self_join']
            or not name.startswith('GDG ') or COMMERCIAL.search(name)
            or re.search(r'\b(?:español|latam|global|online|virtual)\b',name,re.I)
            or city_of(group['city'])!=src['city'] or p['chapterSlug']!=urlsplit(url).path.strip('/')):
        return
    past = []
    for key,block in p['customBlockData']['prefetchedData'].items():
        if f"/event_slim/for_chapter/{group['id']}/" not in key:continue
        for i,row in enumerate(block['data']['results']):
            target = row['url']
            if row['chapter_id']!=group['id'] or not re.fullmatch(r'https://gdg\.community\.dev/events/details/[\w%-]+/',target):
                continue
            if 'status=Live' in key:
                dates = descubrir.channel_dates(row['start_date'],None,src['city'])
                if dates:enqueue(c,'gdg_meeting',target,city=src['city'],website=url,name=name,day=dates['start'])
            elif 'status=Completed' in key and not CLOSED.search(row['title']):
                dates = descubrir.channel_dates(row['start_date'],None,src['city'])
                if dates and dates['start']<=str(descubrir.today()):
                    proof = evidence(url,f'__NEXT_DATA__.props.pageProps.customBlockData.prefetchedData[{key}].data.results[{i}]',
                        chapter={k:group[k] for k in ('id','title','city','url','country','membership_option')},
                        **{k:row[k] for k in ('chapter_id','title','start_date','url')})
                    past.append((dates['start'],proof))
    if past:
        day,proof = max(past,key=lambda pair:pair[0])
        admit(c,name,src['city'],url,proof,day)


def withdraw(c, target, doc, cancelled):
    for row in c.execute("""SELECT e.* FROM events e JOIN organizations o ON o.id=e.organization_id
            WHERE o.kind=? AND e.source_url=? AND e.status='active'""",(KIND,target)).fetchall():
        if cancelled:
            canales.change(c,row['organization_id'],target,dict(row),'EventCancelled',doc,json.loads(row['payload'])['sourceId'])
        else:
            c.execute("UPDATE events SET status='quarantine',status_reason='community_unverified',checked=? WHERE id=?",
                      (student.now(),row['id']))
            c.execute('DELETE FROM activity WHERE event_id=?',(row['id'],))
        # La revisión en cuarentena la registra el trigger de events. Deshacer
        # también la actividad si se canceló el mismo día de la convocatoria.
        c.execute("""UPDATE organizations SET last_activity_at=(
            SELECT max(day) FROM (
                SELECT day FROM activity WHERE organization_id=? AND day<=?
                UNION ALL SELECT json_extract(value_json,'$') FROM evidence
                  WHERE organization_id=? AND field_path='pastActivityDate'))
            WHERE id=? AND last_activity_at=?""",(row['organization_id'],str(descubrir.today()),
                                               row['organization_id'],row['organization_id'],row['start']))


def gdg_meeting(c, src, doc):
    url,_,soup = doc
    event = bevy(soup)['eventData']
    if event.get('url')!=url or event.get('chapter_slug')!=urlsplit(src['website']).path.strip('/'):
        raise ValueError('Evento de otro capítulo')
    proof = evidence(url,'__NEXT_DATA__.props.pageProps.eventData',
        **convocatoria.excerpt(event.get('description')),
        **{k:v for k,v in event.items() if k.startswith('venue_') or k in (
            'id','title','chapter_slug','chapter_title','status','url','start_date_iso','end_date_iso',
            'audience_type','is_hidden','event_timezone')})
    cancelled = event['status'] in ('Cancelled','Canceled') or bool(re.search(r'\bcancel(?:ad[oa]|led|ed)\b',event['title'],re.I))
    item = descubrir.gdg_event(str(soup.find(id='__NEXT_DATA__')),url)
    country = event.get('venue_country_code') or event.get('venue_country')
    if (cancelled or not item or event.get('audience_type')!='IN_PERSON' or CLOSED.search(event['title'])
            or canales.conflicting_date(event,item) or (not country and
                item['city'] not in geografia._POSTAL.get(event.get('venue_zip_code'),set()))):
        withdraw(c,url,proof,cancelled)
        return
    item['modality']='presencial'
    admit(c,src['name'],src['city'],src['website'],proof,item['start'],event=item)


def cncf_index(c, src, doc):
    url,_,soup = doc
    cards = soup.select('a[href^="/cncf/group/"]')
    if not cards:raise ValueError('Índice CNCF vacío')
    for card in cards:
        place = card.select_one('.icon-location + span')
        if not place or not student.plain(place).endswith(', Spain'):continue
        name = student.plain(card.select_one('.card-title'))
        if (name.startswith('Cloud Native ') and re.fullmatch('/cncf/group/[a-z0-9-]+',card['href'])
                and (city:=city_of(student.plain(place)))):
            enqueue(c,'cncf_city',urljoin(url,card['href']),name=name,city=city,location=student.plain(place))


def cncf_city(c, src, doc):
    url,_,soup = doc
    if student.plain(soup.h1)!=src['name'] or src['location'] not in doc[1] or 'Join group' not in doc[1]:
        raise ValueError('Capítulo CNCF distinto')
    for card in soup.select('a[href^="'+urlsplit(url).path+'/event/"]'):
        title = student.plain(card.select_one('.card-title'))
        stamp = card.select_one('.icon-date + span')
        target = urljoin(url,card['href'])
        if not re.fullmatch(re.escape(url)+'/event/[a-z0-9-]+',target):continue
        if CLOSED.search(title):
            proof = evidence(url,'a[href="'+card['href']+'"]',card=student.plain(card))
            withdraw(c,target,proof,bool(re.search('cancel',title,re.I)))
            continue
        if not stamp:continue
        raw = student.plain(stamp)
        match = re.match(r'([A-Z][a-z]{2}) (\d{1,2}), (20\d\d)\b',raw)
        if not match:continue
        month = 'Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec'.split().index(match[1])+1
        day = date(int(match[3]),month,int(match[2])).isoformat()
        proof = evidence(url,'h1, a[href="'+card['href']+'"]',name=src['name'],location=src['location'],
                         title=title,date=raw,url=target,**convocatoria.excerpt(student.plain(card)))
        if day<str(descubrir.today()):
            admit(c,src['name'],src['city'],url,proof,day)
            continue
        # Un enlace a un evento virtual o sin sede acreditada no vale para la agenda.
        place = card.select_one('.icon-location + span')
        if (not place or not student.plain(place).endswith(', '+src['location'])
                or re.search(r'\b(?:hybrid|virtual|online)\b',student.plain(card),re.I)):
            withdraw(c,target,proof,False)
            continue
        proof = evidence(url,'a[href="'+card['href']+'"]',card=student.plain(card),name=src['name'])
        item = dict(name=title,url=target,city=src['city'],type='Meetups',start=day,end=day,
                    sourceId='cncf-'+target.rsplit('/',1)[1],modality='presencial')
        admit(c,src['name'],src['city'],url,proof,day,event=item)


def aws_groups(c, src, doc):
    url,_,soup = doc
    archive = soup.select_one('event-archive[data-static][data-groups]')
    groups = json.loads(archive['data-groups'])
    events = json.loads(archive['data-static'])['events']
    seen = set()
    for i,row in enumerate(events):
        slug = row['userGroupId']
        name = groups.get(slug,'')
        if not name.startswith('AWS User Group ') or row.get('timezone') not in ('Europe/Madrid','Atlantic/Canary'):continue
        chapter = soup.find('a',href=re.compile(r'^/user-groups/'+re.escape(slug)+r'/?$'))
        if not chapter:continue
        label = name.removeprefix('AWS User Group ')
        city = city_of(row.get('city') or '')
        # Evitar atribuir a Galicia, Asturias o Barcelona la sede de un taller
        # itinerante. La abreviatura canaria se contrasta con la ciudad completa.
        if not city or (city_of(label)!=city and not (label=='Las Palmas' and city=='Las Palmas de Gran Canaria')):
            continue
        target = row['url']
        if not re.fullmatch(r'https://www\.meetup\.com/[\w-]+/events/\d+/?',target):continue
        proof = evidence(url,f'event-archive[data-static].events[{i}]',group=name,
                         **convocatoria.excerpt(row.get('description')),
                         **{k:row.get(k) for k in ('userGroupId','title','url','city','venue','status','timezone','startDate','endDate')})
        cancelled = row['status'] in ('CANCELED','CANCELLED')
        if cancelled or CLOSED.search(row['title']):
            withdraw(c,target,proof,cancelled)
            continue
        dates = descubrir.channel_dates(row['startDate'],row.get('endDate'),city)
        if not dates:continue
        day = dates['start']
        item = None
        if row['status']=='PAST' and day<str(descubrir.today()):
            if slug in seen:continue
            seen.add(slug)
        elif row['status']=='AUTO_PUBLISHED' and day>=str(descubrir.today()):
            venue = row.get('venue')
            if not venue or re.search(r'online|virtual|webinar|por confirmar|TBD|save the date',venue+' '+row['title'],re.I):continue
            item = dict(name=row['title'],url=target,city=city,place=dict(venue=venue,source=url),
                        type='Meetups',modality='presencial',sourceId='aws-'+student.key(target),**dates)
        else:continue
        admit(c,name,city,urljoin(url,chapter['href']),proof,day,event=item)


def wp_group(url, city):
    """El slug debe identificar WordPress y la misma ciudad, incluso si cambia de plataforma."""
    match = re.fullmatch(r'https://www\.meetup\.com/([\w-]+)/events/\d+/?',url)
    if not match:
        match = re.fullmatch(r'https://events\.wordpress\.org/group/([\w-]+)/event/[\w%-]+/?',url)
    if not match:return
    slug = estilos.norm(match[1])
    if not re.search('wordpress|wp',slug):return
    label = re.sub('wordpress|wp|meetup|group','',slug)
    if not label or city_of(label)!=city:return
    return url[:match.end(1)]+'/'


def wordpress(c, src, doc):
    url,_,soup = doc
    for name,value in [('country','ES'),('format_type','in-person'),('event_type','meetup')]:
        if not soup.select_one(f'input[checked][name="{name}[]"][value="{value}"]'):
            raise ValueError('WordPress sin filtro de país, formato o tipo')
    script = next(x.string for x in soup.select('script') if x.string and 'globalEventsPayload[' in x.string)
    match = re.search(r'globalEventsPayload\["(\w+)"\]\s*=\s*',script)
    rows = json.JSONDecoder().raw_decode(script,match.end())[0]['events']
    upcoming = src['adapter']=='wp_next'
    for i,row in enumerate(rows):
        if row.get('type')!='Meetup' or not row['location'].endswith(', Spain'):continue
        city = city_of(row['location'])
        if not city:continue
        target = row['url']
        site = wp_group(target,city)
        if not site:continue
        title = row['title'].strip()
        proof = evidence(url,f'globalEventsPayload["{match[1]}"].events[{i}]',format_type='in-person',
                         **convocatoria.excerpt(row.get('description')),
                         **{k:row[k] for k in ('title','url','location','type','timestamp')})
        if CLOSED.search(title) or re.search(r'\b(?:wordcamp|online|virtual|webinar)\b',title,re.I):
            withdraw(c,target,proof,bool(re.search('cancel',title,re.I)))
            continue
        stamp = datetime.fromtimestamp(row['timestamp'],timezone.utc).isoformat()
        dates = descubrir.channel_dates(stamp,None,city)
        if not dates or upcoming!=(dates['start']>=str(descubrir.today())):continue
        # Nombre normalizado a partir del identificador del capítulo y el municipio.
        name = 'WordPress '+city
        item = None
        if upcoming:
            item = dict(name=title,url=target,city=city,type='Meetups',modality='presencial',
                        sourceId='wp-'+student.key(target),**dates)
        admit(c,name,city,site,proof,dates['start'],event=item)
    # Solo una enumeración completa, contrastada dos veces, permite retirar
    # una convocatoria que dejó de anunciarse. Nunca deducir una cancelación.
    if upcoming and re.search(rf'\b{len(rows)} events?\b',doc[1]):
        listed = {r['url'] for r in rows}
        for old in c.execute("""SELECT id,source_url FROM events WHERE status='active'
                AND json_extract(payload,'$.sourceId') LIKE 'wp-%' AND start>=?""",(str(descubrir.today()),)).fetchall():
            missing = old['source_url'] not in listed
            turnos.observe(c,'wp_next',old['source_url'],student.now(),not missing)
            count = c.execute("SELECT empty FROM source_state WHERE via='wp_next' AND url=?",(old['source_url'],)).fetchone()[0]
            if count>=2:withdraw(c,old['source_url'],None,False)


def setup(c):
    local.registry_setup(c)
    c.execute("""CREATE TABLE IF NOT EXISTS community_pages(
        url TEXT PRIMARY KEY,adapter TEXT NOT NULL,context TEXT NOT NULL,seen TEXT NOT NULL)""")


def process(c, src, doc):
    if doc[0]!=src['url']:raise ValueError('Redirección de comunidad')
    if src['adapter']=='gdg_index':
        gdg_index(c,student.gdg_rows(doc[2]))
        return
    handlers = dict(gdg_city=gdg_city,gdg_meeting=gdg_meeting,cncf_index=cncf_index,
                    cncf_city=cncf_city,aws_groups=aws_groups,wp_past=wordpress,wp_next=wordpress)
    handlers[src['adapter']](c,src,doc)


def read(src):
    # No seguir ni siquiera redirecciones de la red hacia Meetup u otro tercero.
    domain = estilos.host(src['url'])
    return student.document(src['url'],allow=lambda url:estilos.host(url)==domain)


def refresh(c, config):
    roots = config.get('comunidades',[])
    if not roots:return
    # Reutilizar el índice de campus. En una instalación anterior puede faltar
    # la cola hasta que vuelva a tocarle turno al directorio.
    if (not c.execute("SELECT 1 FROM community_pages WHERE adapter='gdg_city'").fetchone()
            and not c.execute("SELECT 1 FROM attempts WHERE adapter='gdg'").fetchone()):
        roots = roots+[dict(url=r['url'],adapter='gdg_index') for r in config.get('directories',[]) if r['adapter']=='gdg']
    now = datetime.fromisoformat(student.now())
    def due(src, hours):
        row = c.execute('SELECT last_attempt,failures FROM monitored WHERE url=? AND kind=?',
                        (src['url'],src['adapter'])).fetchone()
        if not row or not row[0]:return True
        if row[1]:hours=min(24,turnos.HOURS*2**min(3,row[1]-1))
        return now-datetime.fromisoformat(row[0])>=timedelta(hours=hours)
    pending = [s for s in roots if due(s,144 if s['adapter'].endswith('index') else 16)]
    for i in range(0,len(pending),4):
        student.each(c,pending[i:i+4],process,reader=read)
    c.execute("DELETE FROM community_pages WHERE julianday(seen)<julianday(?,'-14 days')",(student.now(),))
    for details in (False,True):
        pages = [dict(url=url,adapter=adapter,**json.loads(context)) for url,adapter,context in c.execute("""
            SELECT p.url,p.adapter,p.context FROM community_pages p LEFT JOIN monitored m
            ON p.url=m.url AND p.adapter=m.kind WHERE (p.adapter='gdg_meeting')=?
            ORDER BY m.last_attempt,row_number() OVER (PARTITION BY p.adapter ORDER BY m.last_attempt,p.url),p.url""",(details,))]
        hours = turnos.window('canales')
        pending = [s for s in pages if s.get('day',str(descubrir.today()))>=str(descubrir.today()) and due(s,hours)]
        limit = min(3 if details else 7,turnos.quota(len(pages),hours,3))
        # La primera vuelta completa el censo antes de repetir los índices
        # más pequeños. En las siguientes prima el intento más antiguo.
        batch = pending[:limit]
        for i in range(0,len(batch),4):
            student.each(c,batch[i:i+4],process,reader=read)
