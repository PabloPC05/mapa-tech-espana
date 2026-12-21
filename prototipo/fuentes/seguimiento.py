"""Registro local de ediciones y seguimiento incremental de hackathones."""
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone, timedelta, date
from pathlib import Path
from zoneinfo import ZoneInfo
import json, re, sqlite3
import descubrir, estilos

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT.parent/'datos'
SEEDS = (ROOT/'fuentes/hackathons.json', ROOT/'fuentes/comunidades.json')
FEED = ROOT/'agenda.js'

def now():
    return datetime.now(timezone.utc).replace(microsecond=0)

def today():
    return now().astimezone(ZoneInfo('Europe/Madrid')).date().isoformat()

def db(path=None):
    if path is None:
        DATA.mkdir(exist_ok=True)
        path=DATA/'agenda.sqlite3'
    c=sqlite3.connect(path,timeout=20)
    c.row_factory=sqlite3.Row
    c.executescript("""
    CREATE TABLE IF NOT EXISTS events(
      id TEXT PRIMARY KEY, category TEXT NOT NULL, state TEXT NOT NULL,
      start TEXT, end TEXT, payload TEXT NOT NULL, checked TEXT,
      due TEXT NOT NULL, failures INTEGER NOT NULL DEFAULT 0, error TEXT);
    CREATE INDEX IF NOT EXISTS by_due ON events(category,due);
    CREATE VIEW IF NOT EXISTS event_details AS SELECT id,category,state,start,end,checked,
      json_extract(payload,'$.name') AS name,json_extract(payload,'$.expected') AS expected,
      json_extract(payload,'$.organizer') AS organizer,json_extract(payload,'$.city') AS city,
      json_extract(payload,'$.place.venue') AS venue,json_extract(payload,'$.place.address') AS address,
      json_extract(payload,'$.place.postalCode') AS postal_code,json_extract(payload,'$.place.point') AS venue_point,
      json_extract(payload,'$.coords') AS city_point,json_extract(payload,'$.place.source') AS venue_source,
      json_extract(payload,'$.registration.opens') AS registration_opens,
      json_extract(payload,'$.registration.closes') AS registration_closes,
      json_extract(payload,'$.registration.opensLabel') AS opens_note,
      json_extract(payload,'$.registration.closesLabel') AS closes_note,
      json_extract(payload,'$.registration.status') AS registration_status,
      json_extract(payload,'$.registration.url') AS registration_url,
      json_extract(payload,'$.registration.source') AS registration_source,
      json_extract(payload,'$.sponsors') AS sponsors,json_extract(payload,'$.url') AS event_url
      FROM events;
    CREATE TABLE IF NOT EXISTS history(
      revision INTEGER PRIMARY KEY, id TEXT NOT NULL, changed TEXT NOT NULL, payload TEXT NOT NULL);
    CREATE TABLE IF NOT EXISTS initial_news(id TEXT PRIMARY KEY, labels TEXT NOT NULL);
    CREATE INDEX IF NOT EXISTS revisions_by_event ON history(id,revision);
    CREATE TABLE IF NOT EXISTS seeds(id TEXT PRIMARY KEY, original TEXT NOT NULL);
    CREATE TABLE IF NOT EXISTS jobs(name TEXT PRIMARY KEY, last_success TEXT NOT NULL);
    """)
    return c

def put(c,event,*,checked=None):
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
    old=c.execute('SELECT * FROM events WHERE id=?',(e['id'],)).fetchone()
    e.setdefault('start',None)
    e.setdefault('end',e['start'])
    e.setdefault('sponsors',[])
    if e['start'] and not e['end']:e['end']=e['start']
    if e['end'] and e['end']<e['start']:raise ValueError('Intervalo invertido')
    state='pending' if not e['start'] else ('past' if e['end']<today() else 'confirmed')
    if e.get('cancelled'):state='cancelled'
    payload=json.dumps(e,ensure_ascii=False,sort_keys=True)
    if not old or old['payload']!=payload:
        c.execute('INSERT INTO history(id,changed,payload) VALUES(?,?,?)',(e['id'],now().isoformat(),payload))
    hours=12 if e['type']!='Hackathons' else 0.5 if state=='pending' else 3 if state=='confirmed' else 24
    due=(now()+timedelta(hours=hours)).isoformat() if checked else now().isoformat()
    c.execute("""INSERT OR REPLACE INTO events(id,category,state,start,end,payload,checked,due)
      VALUES(?,?,?,?,?,?,?,?)""",(e['id'],e['type'],state,e['start'],e['end'],payload,checked,due))

def read_feed():
    return json.loads(FEED.read_text().split('=',1)[1].strip().rstrip(';'))

def seed(c):
    if not c.execute('SELECT 1 FROM events').fetchone() and FEED.exists():
        for item in read_feed()['events']:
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
        if old and old[0]==raw:continue
        current=c.execute('SELECT payload,checked FROM events WHERE id=?',(e['id'],)).fetchone()
        if current:
            prior=json.loads(current[0])
            original=json.loads(old[0]) if old else e
            changed={k:v for k,v in e.items() if v!=original.get(k)}
            e=descubrir.combine(prior,changed)
        if e.get('previousStart'):
            prev={**e,'id':e['id']+'-'+e['previousStart'],'start':e['previousStart'],'end':e.get('previousEnd') or e['previousStart']}
            for key in ('expected','previousStart','previousEnd','sponsors','sponsorSource','registration','sponsorLogos'):prev.pop(key,None)
            archive=prev.pop('previousEdition',{})
            put(c,{**prev,**archive})
        put(c,e,checked=current['checked'] if current and not old else None)
        c.execute('INSERT OR REPLACE INTO seeds VALUES(?,?)',(e['id'],raw))

def schedule(c):
    c.execute("UPDATE events SET state='past' WHERE state='confirmed' AND end<?",(today(),))
    return [dict(row) for row in c.execute("""SELECT * FROM events WHERE state IN ('confirmed','pending','cancelled') AND due<=?
        ORDER BY category='Hackathons' DESC,due LIMIT 90""",(now().isoformat(),))]

def extract(e,html,url):
    gdg=descubrir.gdg_event(html,url)
    if gdg and e['url'].rstrip('/')==url.rstrip('/') and e.get('sourceId',gdg['sourceId'])==gdg['sourceId']:
        return descubrir.combine(e,gdg)
    # Exigir coincidencia de nombre y localidad para evitar fechas de noticias y otros eventos.
    for raw in re.findall(r'<script[^>]*ld\+json[^>]*>(.*?)</script>',html,re.I|re.S):
        try:items=list(descubrir.events(json.loads(raw)))
        except (ValueError,TypeError):continue
        for item in items:
            def token(text):return estilos.norm(re.sub(r'20\d\d','',text or ''))
            if token(e['name'])!=token(item.get('name','')):continue
            city,place=descubrir.event_place(item)
            if city and e.get('city') and token(city)!=token(e['city']):continue
            if item.get('location') and not city:continue
            status=str(item.get('eventStatus') or 'EventScheduled').split('/')[-1]
            try:
                a,b=descubrir.dated(item)
            except (TypeError,ValueError,KeyError):
                if item.get('startDate') or not e.get('start'):continue
                a=b=None
            if a:
                if b.isoformat()<today() or not 0<=(b-a).days<=30:continue
                if e.get('start') and str(a)!=e['start']:
                    if status!='EventRescheduled' or descubrir.iso_day(item.get('previousStartDate'))!=e['start']:continue
            if status=='EventCancelled' and a and e.get('start')==str(a):return {**e,'cancelled':True}
            if status not in ('EventScheduled','EventRescheduled'):continue
            event=descubrir.combine(e,descubrir.fields(item,url))
            if a:
                event.update(start=str(a),end=str(b))
                for key in ('expected','cancelled'):event.pop(key,None)
            if city and not e.get('city'):event.update(city=city,coords=descubrir.CITIES[city])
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
    if e.get('start') or estilos.host(url).removeprefix('www.') not in ('hackvigo.com','vixia.osix.tech','hackupc.com'):return e
    titles=re.findall(r'<(?:title|h1)\b[^>]*>(.*?)</(?:title|h1)>',html,re.I|re.S)
    titles+=re.findall(r'<meta [^>]*(?:name="description"|property="og:title")[^>]*content="([^"]+)"',html,re.I)
    for title in titles:
        if estilos.norm(e['name']) not in estilos.norm(title) or re.search('inscrip|registro|previst|pendiente|provisional|por confirmar|estimad',title,re.I):continue
        match=re.search(r'(?:del )?(\d{1,2})\s*(?:al|[-–])\s*(\d{1,2}) de ([a-z]+) de (20\d\d)',title.lower())
        if not match:continue
        a,b,month,year=match.groups()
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
        updated=extract(e,html,url)
        if estilos.host(url)=='dev.events':
            target=estilos.Page(html).link
            if target:
                try:
                    page,source=estilos.fetch(target)
                    updated=extract(updated,page,source)
                except Exception as exc:
                    print('Fuente complementaria no disponible',e['id'],type(exc).__name__)
        updated=sponsor_section(dated_heading(updated,html,url),html,url)
        if estilos.host(url).removeprefix('www.') == 'hackasturias.com':
            try:
                faq, faq_url = estilos.fetch('https://hackasturias.com/faq')
                updated = asturias_registration(updated, faq, faq_url)
            except (OSError, ValueError):
                pass
        if e['id']=='hackupc':updated=upc_partners(updated,html)
        if e['id']=='hackudc2027acoruna':
            try:updated=udc_partners(updated)
            except Exception as exc:
                print('Entidades de HackUDC sin actualizar',type(exc).__name__)
        return updated,None
    except Exception as exc:return None,type(exc).__name__

def poll(c):
    rows=schedule(c)
    c.commit()
    with ThreadPoolExecutor(max_workers=4) as pool:
        for row,(event,error) in zip(rows,pool.map(check,rows)):
            if error:
                delay=min(360,10*2**min(6,row['failures']))
                c.execute('UPDATE events SET failures=failures+1,error=?,due=? WHERE id=?',
                          (error,(now()+timedelta(minutes=delay)).isoformat(),row['id']))
            else:put(c,event,checked=now().isoformat())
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

def publish(c):
    schedule(c)
    events=[]
    for row in c.execute("""SELECT * FROM events WHERE state IN ('confirmed','pending')
                      ORDER BY start IS NULL,start,id"""):
        item=json.loads(row['payload'])
        if item.get('missing') and (date.fromisoformat(today())-date.fromisoformat(item['missing'])).days>=3:continue
        events.append({**item,'status':row['state'],'checkedAt':row['checked'],'news':news(c,row['id'])})
    if not events:return
    current=read_feed() if FEED.exists() else {}
    if current.get('updatedAt') and current.get('events')==events and current.get('asOf')==today():return
    feed=dict(asOf=today(),updatedAt=now().isoformat(),cities=descubrir.CITIES,events=events)
    temp=FEED.with_suffix('.tmp')
    temp.write_text('const feed='+json.dumps(feed,ensure_ascii=False,indent=2)+';\n')
    temp.replace(FEED)
    print(len(events),'eventos publicados localmente')

def merge(c,events):
    tracked={r[0] for r in c.execute('SELECT id FROM seeds')}
    for row in c.execute("SELECT id,payload FROM events WHERE category!='Hackathons' AND state='confirmed'").fetchall():
        if row['id'] in tracked:continue
        if row['id'] not in events or events[row['id']].get('conflict'):
            item=json.loads(row['payload'])
            item.setdefault('missing',today())
            put(c,item)
    sources={json.loads(r[0])['url'].rstrip('/') for r in c.execute('SELECT original FROM seeds')}
    pending={(json.loads(r['payload'])['url'].rstrip('/'),estilos.norm(json.loads(r['payload'])['name'])):r['id']
             for r in c.execute("SELECT id,payload FROM events WHERE state='pending'")}
    for e in events.values():
        if e['url'].rstrip('/') in sources:continue
        if e.get('conflict') or e['id'] in tracked:continue
        key=(e['url'].rstrip('/'),estilos.norm(e['name']))
        if key in pending:e=dict(e,id=pending[key])
        old=c.execute('SELECT * FROM events WHERE id=?',(e['id'],)).fetchone()
        if old:
            prior=json.loads(old['payload'])
            if prior.get('start') and not e.get('start'):continue
            if prior.get('start') and prior['start']!=e.get('start'):
                print('Fecha por contrastar',e['id'],e.get('start'))
                continue
            e=descubrir.combine(prior,e)
            e.pop('missing',None)
            if e.get('start'):e.pop('expected',None)
        put(c,e,checked=old['checked'] if old else None)
        if old:
            c.execute('UPDATE events SET due=?,failures=?,error=? WHERE id=?',
                      (old['due'],old['failures'],old['error'],e['id']))
    c.execute("INSERT OR REPLACE INTO jobs VALUES('full',?)",(now().isoformat(),))

def due_full(c):
    row=c.execute("SELECT last_success FROM jobs WHERE name='full'").fetchone()
    return not row or datetime.fromisoformat(row[0])<now()-timedelta(hours=12)
