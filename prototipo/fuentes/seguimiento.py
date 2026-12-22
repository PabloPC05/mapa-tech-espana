"""Registro local de ediciones y seguimiento incremental de hackathones."""
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone, timedelta, date
from pathlib import Path
from zoneinfo import ZoneInfo
import json, re
import descubrir, estilos, publicacion, evidencia, territorio, previsiones
import db as database
import merge as reconciliation
import overrides

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT.parent/'datos'
SEEDS = (ROOT/'fuentes/hackathons.json', ROOT/'fuentes/comunidades.json')
FEED = ROOT/'agenda.json'
REVIEWS = json.loads((ROOT/'fuentes/revisiones.json').read_text())

def rejected(e):
    return any(e['url']==r['url'] and e.get('start')==r['start'] for r in REVIEWS)

def now():
    return datetime.now(timezone.utc).replace(microsecond=0)

def today():
    return now().astimezone(ZoneInfo('Europe/Madrid')).date().isoformat()

def db(path=None):
    return database.connect(path if path is not None else DATA/'agenda.sqlite3')

def normalized_event(event):
    e=dict(event)
    e.pop('checkedAt',None)
    e.pop('news',None)
    e.pop('status',None)
    place=e.get('place',{})
    if place.get('venue') and e.get('city') and not descubrir.specific_venue(place['venue'],e['city']):
        e['place']={k:v for k,v in place.items() if k!='venue'}
        if set(e['place'])<={'source'}:e.pop('place')
    for key in ('place','registration'):
        if e.get(key):e[key]={'source':e['url'],**e[key]}
    e.setdefault('start',None)
    e.setdefault('end',None if e.get('endUnknown') else e['start'])
    e.setdefault('sponsors',[])
    if e['start']:
        for field in ('expectedMonth','expectedStart','expectedEnd','expectedSource','expectedQuote'):
            e.pop(field,None)
        if not e['end'] and not e.get('endUnknown'):e['end']=e['start']
    if e['end'] and e['end']<e['start']:raise ValueError('Intervalo invertido')
    return e


def put(c,event,*,checked=None,local_zone=None):
    e=normalized_event(event)
    old=c.execute('SELECT * FROM events WHERE id=?',(e['id'],)).fetchone()
    day=now().astimezone(ZoneInfo(local_zone)).date().isoformat() if local_zone else today()
    state='pending' if not e['start'] else ('past' if e['end'] and e['end']<day else 'confirmed')
    if e.get('postponed'):state='postponed'
    if e.get('cancelled'):state='cancelled'
    payload=json.dumps(e,ensure_ascii=False,sort_keys=True)
    if old and old['status']=='active' and old['payload']!=payload:
        # Una lectura sin validación no puede sustituir una versión acreditada.
        database.quarantine(c,e['id'],e,'unverified_change')
        c.execute('UPDATE events SET checked=coalesce(?,checked),due=? WHERE id=?',
                  (checked,(now()+timedelta(hours=12)).isoformat(),e['id']))
        return
    if not old or old['payload']!=payload:
        c.execute('INSERT INTO history(id,changed,payload) VALUES(?,?,?)',(e['id'],now().isoformat(),payload))
    hours=12 if e['type']!='Hackathons' else 0.5 if state=='pending' else 3 if state=='confirmed' else 24
    due=(now()+timedelta(hours=hours)).isoformat() if checked else now().isoformat()
    c.execute("""INSERT INTO events(id,category,state,start,end,payload,checked,due,status,status_reason)
      VALUES(?,?,?,?,?,?,?,?,CASE WHEN ? IN ('past','cancelled') THEN 'archived' ELSE 'pending' END,?)
      ON CONFLICT(id) DO UPDATE SET category=excluded.category,state=excluded.state,start=excluded.start,
      end=excluded.end,payload=excluded.payload,checked=coalesce(excluded.checked,events.checked),
      due=excluded.due,updated_at=CURRENT_TIMESTAMP,error=NULL,failures=0""",(e['id'],e['type'],state,e['start'],e['end'],payload,checked,due,state,state if state in ('past','cancelled') else None))

def read_feed():
    return json.loads(FEED.read_text())

def editorial(prior,original,latest):
    # Tres versiones: lo observado en la web, la edición anterior y la actual.
    original=original if isinstance(original,dict) else {}
    prior=prior if isinstance(prior,dict) else {}
    result=dict(prior)
    for k in original.keys()-latest.keys():
        result.pop(k,None)
    for k,value in latest.items():
        if k in original and original[k]==value:continue
        if isinstance(value,dict):
            result[k]=editorial(result.get(k) or {},original.get(k) or {},value)
        else:result[k]=value
    if latest.get('start') and result.get('start')!=prior.get('start'):
        result['end']=latest.get('end') or latest['start']
        result.pop('expected',None)
    return result

def seed(c):
    if not c.execute('SELECT 1 FROM events').fetchone() and FEED.exists():
        snapshot=read_feed()
        baseline=FEED.parent/'fuentes/editorial-baseline.json'
        originals=json.loads(baseline.read_text()) if baseline.exists() else snapshot.get('editorial',{})
        for identifier,original in originals.items():
            c.execute('INSERT OR IGNORE INTO seeds VALUES(?,?)',(identifier,json.dumps(original,sort_keys=True)))
        for item in snapshot['events']+snapshot.get('cancelled',[]):
            put(c,item,checked=item.get('checkedAt'))
            if item.get('news'):
                c.execute('INSERT OR REPLACE INTO initial_news VALUES(?,?)',(item['id'],json.dumps(item['news']['labels'])))
                c.execute('UPDATE history SET changed=? WHERE id=?',(item['news']['at'],item['id']))
    records = (item for path in SEEDS if path.exists() for item in json.loads(path.read_text()))
    for s in records:
        estilos.host(s['url'])
        e=dict(s,type=s.get('type','Hackathons'),origin=estilos.host(s['url']).removeprefix('www.'))
        raw=json.dumps(e,sort_keys=True)
        old=c.execute('SELECT original FROM seeds WHERE id=?',(e['id'],)).fetchone()
        archived=e.get('previousStart')
        if old and old[0]==raw and c.execute('SELECT 1 FROM events WHERE id=?',(e['id'],)).fetchone():
            if not archived or c.execute('SELECT 1 FROM events WHERE id=?',(e['id']+'-'+archived,)).fetchone():continue
        current=c.execute('SELECT payload,checked FROM events WHERE id=?',(e['id'],)).fetchone()
        if current:
            prior=json.loads(current[0])
            original=json.loads(old[0]) if old else {}
            e=editorial(prior,original,e)
        if e.get('previousStart'):
            prev={**e,'id':e['id']+'-'+e['previousStart'],'start':e['previousStart'],'end':e.get('previousEnd') or e['previousStart']}
            for key in ('expected','previousStart','previousEnd','sponsors','sponsorSource','registration','sponsorLogos'):prev.pop(key,None)
            archive=prev.pop('previousEdition',{})
            put(c,{**prev,**archive})
        put(c,e,checked=current['checked'] if current else None)
        if old and old[0]!=raw:c.execute('UPDATE events SET due=? WHERE id=?',(now().isoformat(),e['id']))
        c.execute('INSERT OR REPLACE INTO seeds VALUES(?,?)',(e['id'],raw))
    for review in REVIEWS:
        c.execute('''UPDATE events SET state='excluded' WHERE start=?
                     AND json_extract(payload,'$.url')=?''',(review['start'],review['url']))
    c.execute('''INSERT OR IGNORE INTO source_events(source_id,event_id)
                 SELECT COALESCE(json_extract(payload,'$.source_id'),
                    CASE WHEN json_extract(payload,'$.url') LIKE 'https://dev.events/%' THEN 'dev.events'
                         ELSE 'discovery' END), id FROM events
                 WHERE id NOT IN (SELECT id FROM seeds) AND state IN ('confirmed','pending')''')

def schedule(c):
    c.execute("UPDATE events SET state='past' WHERE state IN ('cancelled','postponed') AND end<date(?,'-30 days')",(today(),))
    c.execute("UPDATE events SET state='past' WHERE state='confirmed' AND end<?",(today(),))
    return [dict(row) for row in c.execute("""SELECT * FROM events WHERE state IN ('confirmed','pending','cancelled','postponed') AND status IN ('active','pending') AND due<=?
        ORDER BY category='Hackathons' DESC,due LIMIT 90""",(now().isoformat(),))]

def extract(e,html,url,*,official=False):
    gdg=descubrir.gdg_event(html,url)
    if gdg and e['url'].rstrip('/')==url.rstrip('/') and e.get('sourceId',gdg['sourceId'])==gdg['sourceId']:
        return descubrir.combine(e,gdg)
    def identity(text):
        return estilos.norm(re.sub(r'\b20\d\d\b','',str(text or '').split(' · ')[0]))
    matches=[]
    candidates=[]
    for raw in re.findall(r'<script[^>]*ld\+json[^>]*>(.*?)</script>',html,re.I|re.S):
        try:items=list(descubrir.events(json.loads(raw)))
        except (ValueError,TypeError):continue
        for item in items:
            candidates.append(item)
            if identity(e['name'])!=identity(item.get('name')):continue
            city,place=descubrir.event_place(item)
            known=e.get('city')
            if known and city and descubrir.CITY_KEYS.get(estilos.norm(known),known)!=city:continue
            if item.get('location') and not city:continue
            status=str(item.get('eventStatus') or 'EventScheduled').split('/')[-1]
            try:
                a,b=descubrir.dated(item)
            except (TypeError,ValueError,KeyError):
                if item.get('startDate'):continue
                a=b=None
            if a and (b.isoformat()<today() or not 0<=(b-a).days<=30):continue
            matches.append((item,city,place,status,a,b))
    # En la página enlazada por dev.events solo se enriquecen datos de la misma sesión.
    if official and not matches and len(candidates)==1 and not e.get('sharedPage') and e.get('start'):
        item=candidates[0]
        if (descubrir.event_place(item)[0]==e.get('city') and descubrir.iso_day(item.get('startDate'))==e['start']
                and str(item.get('eventStatus','EventScheduled')).split('/')[-1]=='EventScheduled'):
            fields=descubrir.fields(item,url)
            return descubrir.combine(e,{k:v for k,v in fields.items() if k in ('organizer','registration','place','detailSource')})
    # Una sesión con fecha coincidente tiene prioridad en listados recurrentes.
    for item,city,place,status,a,b in sorted(matches,key=lambda m:str(m[4])!=e.get('start')):
        if a and e.get('start') and str(a)!=e['start']:
            explicit=status=='EventRescheduled' and descubrir.iso_day(item.get('previousStartDate'))==e['start']
            link=descubrir.public_url(item.get('url') or url,url)
            unique=(len(matches)==1 and link and link.rstrip('/')==e['url'].rstrip('/')
                    and a.year==int(e['start'][:4]) and not e.get('sharedPage'))
            if not (explicit or unique):continue
        if status in ('EventCancelled','EventPostponed'):
            if not e.get('start'):continue
            if a and e['start']!=str(a):continue
            if not a and (len(matches)!=1 or e.get('sharedPage') or url.rstrip('/')!=e['url'].rstrip('/')):continue
            return {**e,'cancelled':status=='EventCancelled','postponed':status=='EventPostponed'}
        if status not in ('EventScheduled','EventRescheduled'):continue
        if not e.get('start') and len(matches)>1:continue
        event=descubrir.combine(e,descubrir.fields(item,url))
        if a:
            if e.get('start') and e['start']!=str(a):
                event['previousStartDate']=e['start']
                for field in ('startAt','endAt'):
                    if (event.get(field) or '')[:10]!=str(a if field=='startAt' else b):event.pop(field,None)
            event.update(start=str(a),end=str(b))
            for key in ('expected','cancelled','postponed'):event.pop(key,None)
        if city and not e.get('city'):event.update(city=city,coords=descubrir.coords(city,place))
        return event
    return e

def sponsor_section(e,html,url):
    # La sección de Asturias mezcla patrocinio, infraestructura y coorganización.
    if estilos.host(url).removeprefix('www.')!='hackasturias.com':return e
    section=html.partition('id="sponsors"')[2].partition('</section>')[0]
    direct=[]
    infra=[]
    logos = dict(e.get('sponsorLogos', {}))
    for match in re.finditer(r'<a [^>]+?sponsor-link[^>]+aria-label="([^"]+)"[^>]*>(.*?)</a>',section,re.S):
        name,body=match.groups()
        if not 1<len(name)<100:continue
        tier=re.sub('<[^>]+>',' ',body).strip().lower()
        if tier in ('oro','plata','bronce','gold','silver','bronze'):
            direct.append(name)
        elif name in e.get('infrastructureSponsors', []):
            infra.append(name)
        else:
            continue
        image = re.search(r'<img\b[^>]*\bsrc=["\']([^"\']+)["\']', body, re.I)
        if image and (logo := descubrir.public_url(image[1], url)):
            logos[name] = logo
    if not direct:return e
    return {**e,'sponsors':list(dict.fromkeys(direct)),'infrastructureSponsors':infra,'sponsorLogos':logos,'sponsorSource':url.rstrip('/')+'/#sponsors'}

def dated_heading(e,html,url):
    # Nunca convertir un mes, una fecha de noticias o una convocatoria en la fecha del evento.
    if e.get('start') or e.get('type')!='Hackathons':return e
    titles=re.findall(r'<(?:title|h1)\b[^>]*>(.*?)</(?:title|h1)>',html,re.I|re.S)
    titles+=re.findall(r'<meta [^>]*(?:name="description"|property="og:title")[^>]*content="([^"]+)"',html,re.I)
    for title in titles:
        if estilos.norm(e['name']) not in estilos.norm(title) or re.search('inscrip|registro|previst|pendiente|provisional|por confirmar|estimad',title,re.I):continue
        match=re.search(r'(?:del )?(\d{1,2})\s*(?:al|[-–])\s*(\d{1,2}) de ([a-z]+) de (20\d\d)',title.lower())
        if not match:
            eng=re.search(r'([a-z]+) (\d{1,2})\s*[-–]\s*(\d{1,2})(?:,? (20\d\d))?',title.lower())
            year=re.search(r'\b20\d\d\b',title)
            if not eng or not year or re.search('registration|deadline|tentative',title,re.I):continue
            months='january february march april may june july august september october november december'.split()
            if eng[1] not in months:continue
            a,b,month,year=eng[2],eng[3],descubrir.MONTHS[months.index(eng[1])],year[0]
        else:a,b,month,year=match.groups()
        try:
            days=[date(int(year),descubrir.MONTHS.index(month)+1,int(x)) for x in (a,b)]
        except ValueError:continue
        if days[0].isoformat()>=today() and days[1]>=days[0]:
            return {**e,'expected':None,'start':str(days[0]),'end':str(days[1])}
    return e

def asturias_registration(event, html, url):
    answer = re.search(r'¿Cuándo abren las inscripciones\?(.{0,1800})', html, re.I | re.S)
    if not answer:
        return event
    words = re.sub(r'<[^>]+>', ' ', answer[1])
    week = re.search(r'la semana del (\d{1,2}) de ([a-záéíóú]+)', words, re.I)
    if event.get('registration',{}).get('opens') or not week:
        return event
    return {**event, 'registration': {**event.get('registration', {}),
            'opensLabel': f'Semana del {week[1]} de {week[2]} · día exacto por anunciar', 'source': url}}

def udc_partners(event):
    endpoint='https://api.hackudc.com/api/public/sponsors'
    raw,_=estilos.fetch(endpoint)
    rows=json.loads(raw)['items']
    if not isinstance(rows,list):raise ValueError('Formato de entidades desconocido')
    def names(kind):
        return list(dict.fromkeys(r['name'].strip() for r in rows
            if r.get('kind')==kind and isinstance(r.get('name'),str) and r['name'].strip()))
    logos = {row['name'].strip(): logo for row in rows
             if row.get('kind') in ('sponsor', 'collaborator') and isinstance(row.get('name'), str)
             and (logo := descubrir.public_url(row.get('logoUrl'), endpoint))}
    return dict(event, sponsors=names('sponsor'), collaborators=names('collaborator'),
                sponsorLogos=logos, sponsorSource=endpoint)

def upc_partners(event,html):
    # La portada mezcla patrocinadores y partners. Conservar cada edición por separado.
    edition=re.search(r'<title[^>]*>HackUPC (20[0-9]{2})',html,re.I)
    if not edition:return event
    year=edition[1]
    labels={'bendingspoons':'Bending Spoons','inditexTech':'Inditex Tech','jetbrains':'JetBrains',
            'pears':'Pears','mecalux':'Mecalux'}
    logos={}
    for tag in re.findall(r'<img\b[^>]+>',html,re.I):
        attrs=dict(re.findall(r'(src|alt)="([^"]+)"',tag))
        if not attrs.get('src','').startswith('/Sponsors/') or not attrs.get('alt'):continue
        name=labels.get(attrs['alt'],attrs['alt'])
        if link:=descubrir.public_url(attrs['src'],'https://hackupc.com/'):logos[name]=link
    if not logos:return event
    info=dict(sponsors=list(logos),sponsorLogos=logos,sponsorSource='https://hackupc.com/')
    if (event.get('start') or '').startswith(year):return {**event,**info}
    if (event.get('previousStart') or '').startswith(year):
        return {**event,'previousEdition':{**event.get('previousEdition',{}),**info}}
    return event

def check(row):
    e=json.loads(row['payload'])
    try:
        html,url=estilos.fetch(e.get('watchUrl') or e['url'])
        e.pop('sharedPage',None)
        if row.get('shared'):e['sharedPage']=True
        updated=extract(e,html,url)
        if row.get('shared'):updated['sharedPage']=True
        if estilos.host(url)=='dev.events':
            target=estilos.Page(html).link
            if target:
                try:
                    page,source=estilos.fetch(target)
                    updated=extract(updated,page,source,official=True)
                except Exception as exc:
                    print('Fuente complementaria no disponible',e['id'],type(exc).__name__)
        updated=sponsor_section(dated_heading(updated,html,url),html,url)
        if estilos.host(url).removeprefix('www.') == 'hackasturias.com':
            try:
                faq, faq_url = estilos.fetch('https://hackasturias.com/faq')
                updated = asturias_registration(updated, faq, faq_url)
            except Exception as exc:
                print('FAQ sin actualizar',type(exc).__name__)
        if estilos.host(url).removeprefix('www.')=='hackupc.com':updated=upc_partners(updated,html)
        if estilos.host(url).removeprefix('www.')=='hackudc.com':
            try:updated=udc_partners(updated)
            except Exception as exc:
                print('Entidades de HackUDC sin actualizar',type(exc).__name__)
        try:
            updated,row['digest']=evidencia.fallback(updated,html,url,today(),row.get('digest'))
        except Exception as exc:
            print('Sin evidencia adicional',e['id'],type(exc).__name__)
        return previsiones.enrich(updated,html,url,today()),None
    except Exception as exc:return None,type(exc).__name__

def poll(c):
    rows=schedule(c)
    shared={r[0] for r in c.execute("SELECT json_extract(payload,'$.url') FROM events WHERE state IN ('confirmed','pending') GROUP BY 1 HAVING COUNT(*)>1")}
    for row in rows:
        row['shared']=json.loads(row['payload'])['url'] in shared
        seen=c.execute('SELECT digest FROM page_hashes WHERE event_id=?',(row['id'],)).fetchone()
        row['digest']=seen[0] if seen else None
    c.commit()
    with ThreadPoolExecutor(max_workers=4) as pool:
        for row,(event,error) in zip(rows,pool.map(check,rows)):
            if error:
                delay=min(360,10*2**min(6,row['failures']))
                c.execute('UPDATE events SET failures=failures+1,error=?,due=?,checked=? WHERE id=?',
                          (error,(now()+timedelta(minutes=delay)).isoformat(),now().isoformat(),row['id']))
            else:
                put(c,event,checked=now().isoformat())
                if row.get('digest'):
                    c.execute('INSERT OR REPLACE INTO page_hashes VALUES(?,?)',(row['id'],row['digest']))
            c.commit()
    print('Revisados',len(rows),'eventos')

def news(c,identifier):
    """Fecha de detección de la última novedad material, nunca fecha de publicación."""
    previous=None
    last=None
    for row in c.execute('SELECT changed,payload FROM history WHERE id=? ORDER BY revision',(identifier,)):
        item=json.loads(row['payload'])
        reg=item.get('registration',{})
        place=item.get('place',{})
        now_fields={'Fechas':(item.get('start'),item.get('end'),item.get('expected')),
                    'Inscripción':tuple(reg.get(k) for k in ('opens','closes','opensLabel','closesLabel','status')),
                    'Sede':(item.get('city'),place.get('venue'),place.get('address'),place.get('postalCode')),
                    'Patrocinio':tuple(sorted(item.get('sponsors',[])))}
        labels=[k for k in now_fields if now_fields[k]!=previous[k]] if previous else ['En agenda']
        if not previous:
            snapshot=c.execute('SELECT labels FROM initial_news WHERE id=?',(identifier,)).fetchone()
            if snapshot:labels=json.loads(snapshot[0])
        if labels:last=dict(at=row['changed'],labels=labels)
        previous=now_fields
    return last

def review_locations(c,geocode=False):
    overrides.review_locations(c,put,geocode)

def snapshot(c,geocode=False):
    review_locations(c,geocode)
    schedule(c)
    events=[]
    inactive=[]
    series={}
    for row in c.execute("""SELECT * FROM events WHERE (status='active' OR
                      (state IN ('cancelled','postponed') AND verified_at IS NOT NULL AND status='archived'))
                      AND state IN ('confirmed','pending','cancelled','postponed')
                      ORDER BY start IS NULL,start,id"""):
        item=json.loads(row['payload'])
        item['verifiedAt']=row['verified_at']
        item['sourceUrl']=row['source_url']
        item['organizationId']=row['organization_id']
        item['name']=item['name'].replace('\u200b','').strip()
        if row['state']=='confirmed' and re.fullmatch(r'https://www[.]meetup[.]com/[\w-]+/events/[\w-]+/?',item['url']):
            item.setdefault('registration',dict(url=item['url'],source=item['url']))
            # Meetup también publica series con un UID distinto por sesión.
            key=(item['url'].split('/')[3],item['name'],item.get('city'),(item.get('place') or {}).get('venue'))
            dates=series.setdefault(key,[])
            day=date.fromisoformat(item['start'])
            if dates and (day-dates[-1]).days not in (7,14,21,28,35):
                dates.clear()
            dates.append(day)
            if len(dates)>3:continue
        if not item.get('origin') and item['url'].startswith('https://dev.events/'):
            item['origin']='dev.events'
        collection=inactive if row['state'] in ('cancelled','postponed') else events
        collection.append({**item,**territorio.lugar(item),'status':row['state'],'checkedAt':row['checked'],'news':news(c,row['id'])})
    current=read_feed() if FEED.exists() else {}
    feed=dict(asOf=today(),events=events,cancelled=inactive,headlines=[],scope='student')
    if current.get('updatedAt') and all(current.get(k)==v for k,v in feed.items()):return False
    feed['updatedAt']=datetime.now(timezone.utc).isoformat()
    return feed

def publish(c,feed=None):
    if feed is None:
        feed=snapshot(c)
    if not feed:return False
    if FEED.exists() and read_feed().get('scope')!='student':
        raise ValueError('Primera publicación estudiantil pendiente de aprobación')
    events=feed['events']
    publicacion.atomic(FEED,json.dumps(feed,ensure_ascii=False,separators=(',',':')).encode())
    print(len(events),'eventos publicados localmente')
    return True

def merge(c,events,source_id,*,complete=False):
    return reconciliation.merge(c,events,source_id,complete=complete,put=put,rejected=rejected,today=today)

def record_source(c,source_id,kind,url,count,error=None,etag=None):
    old=c.execute('SELECT * FROM sources WHERE source_id=?',(source_id,)).fetchone()
    previous=old['last_count'] if old else 0
    alerts=[]
    if previous>5 and count==0:
        alerts.append(f'{source_id}: de {previous} eventos a cero')
        error=error or 'Caída de cobertura'
    failures=(old['consecutive_failures'] if old else 0)+1 if error else 0
    if failures>=3:alerts.append(f'{source_id}: {failures} fallos consecutivos')
    stamp=now().isoformat()
    last_ok=(old['last_ok'] if old else None) if error else stamp
    c.execute('''INSERT OR REPLACE INTO sources
       (source_id,kind,url,last_ok,consecutive_failures,etag,last_attempt,last_count,error)
       VALUES(?,?,?,?,?,?,?,?,?)''',(source_id,kind,url,last_ok,failures,etag or (old['etag'] if old else None),
                                     stamp,previous if error else count,error))
    return alerts

def due_full(c):
    last=c.execute("SELECT last_success FROM jobs WHERE name='attempt'").fetchone()
    if last and datetime.fromisoformat(last[0])>now()-timedelta(minutes=30):return False
    row=c.execute("SELECT last_success FROM jobs WHERE name='full'").fetchone()
    return not row or datetime.fromisoformat(row[0])<now()-timedelta(hours=12)
