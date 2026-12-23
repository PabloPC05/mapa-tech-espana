"""Listados nacionales 11F. Separar las visitas concertadas de la agenda con fecha."""
import json,re
from datetime import datetime
from urllib.parse import urljoin,urlsplit
from collections import Counter

import estilos,geografia,descubrir,rastreo

LABELS={'talks':'charlas 11f confirmadas','centers':'actividades 11f'}
PROVINCES={'alicante':'alacant','valencia':'valencia','castellon':'castello','vizcaya':'bizkaia',
           'alava':'araba','guipuzcoa':'gipuzkoa','islasbaleares':'illesbalears'}
CANCEL=re.compile(r'\b(?:cancelad[ao]s?|aplazad[ao]s?|suspendid[ao]s?|pospuest[ao]s?)\b',re.I)
PENDING=re.compile(r'\b(?:por (?:definir|determinar|confirmar|concretar)|pendiente de|puedo dar|podr[ií]a dar|sin t[ií]tulo|provisional)\b',re.I)
LEVEL=re.compile(r'\b(?:ESO|bachillerato|primaria|FP|universidad|secundaria|formación profesional)\b',re.I)


def setup(c):
    # Sin nombres de ponentes, datos de contacto ni coordenadas de centros.
    c.execute("""CREATE TABLE IF NOT EXISTS school_announcements(
        source TEXT,external_id INTEGER,title TEXT,title_key TEXT,municipality_id TEXT REFERENCES municipalities,
        is_ai INTEGER,fields TEXT,first_seen TEXT,checked_at TEXT,current INTEGER,
        PRIMARY KEY(source,external_id))""")


def index(c,src,doc):
    from student import plain,each
    url,_,page=doc
    if url!=src['url'] or not page:raise ValueError('Directorio 11F inesperado')
    links={}
    for a in page.select('a[href]'):
        target=urljoin(url,a['href'])
        p=urlsplit(target)
        if (p.scheme!='https' or p.netloc!=urlsplit(url).netloc or p.query or p.fragment
                or not re.fullmatch(r'/lista-de-[a-z-]+/',p.path)):continue
        for kind,label in LABELS.items():
            if label in plain(a).casefold():
                links[kind,target]=dict(adapter='oncef_'+kind,url=target,kind=kind,_channel=url,anchor=str(a))
    if not links or len({k for k,u in links})!=len(links) or len({u for k,u in links})!=len(links):raise ValueError('Listados 11F ambiguos o ausentes')
    each(c,list(links.values()),listing,nested=True)


def city_of(c,row):
    from student import town
    city=geografia.canonical_city(row['city'])
    if not city:
        city=geografia.canonical_city(f"{row['city']} ({row['province']})")
    if not city:return
    code=town(c,city)
    place=c.execute("SELECT province FROM municipalities WHERE id=?",(code,)).fetchone()
    province=estilos.norm(row['province'])
    if place and estilos.norm(place[0])==PROVINCES.get(province,province):return city,code


def listing(c,src,doc):
    from student import now
    import charlas
    url,_,page=doc
    kind=src['kind']
    if url!=src['url'] or not page:raise ValueError('Listado redirigido')
    tag=page.find('script',id='oncefebrero-'+kind+'-list-shortcode-js-extra')
    script=str(tag.string or '') if tag else ''
    match=re.search(r'\bvar\s+oncefebrero'+kind.title()+r'Data\s*=\s*',script)
    if not match:raise ValueError('Formato de listado desconocido')
    rows=json.JSONDecoder().raw_decode(script,match.end())[0][kind]
    if not isinstance(rows,list) or not rows or len(rows)>5000:raise ValueError('Listado vacío o truncado')
    stamp=now()
    c.execute('INSERT OR REPLACE INTO discovered_agendas VALUES(?,?,?,?)',(src['_channel'],url,src['anchor'],stamp))
    if kind=='talks':c.execute("UPDATE school_announcements SET current=0 WHERE source=?",(url,))
    ids=set()
    for row in rows:
        number=row.get('id')
        if type(number)!=int or number<=0 or number in ids:raise ValueError('Identidad 11F ambigua')
        ids.add(number)
        if not all(isinstance(row.get(k),str) for k in ('title','city','province')):continue
        title=row['title'].strip()
        place=city_of(c,row)
        valid=(place and 7<=len(title)<=180 and not re.search(r'@|https?://|\d{9}',title)
               and not CANCEL.search(title) and not PENDING.search(title)
               and estilos.norm(title) not in ('presencial','informacion','sintitulo'))
        if kind=='centers':
            activity(c,src,row,place[0] if valid else None)
        elif (valid and row.get('format')==['Presencial'] and isinstance(row.get('level'),list)
              and any(LEVEL.search(str(x)) for x in row['level'])):
            evidence={k:row[k] for k in ('id','title','province','city','format','level')}
            c.execute("""INSERT INTO school_announcements VALUES(?,?,?,?,?,?,?,?,?,1)
                ON CONFLICT(source,external_id) DO UPDATE SET title=excluded.title,title_key=excluded.title_key,
                municipality_id=excluded.municipality_id,is_ai=excluded.is_ai,fields=excluded.fields,
                checked_at=excluded.checked_at,current=1""",
                (url,number,title,estilos.norm(title),place[1],int(bool(charlas.AI.search(title))),
                 json.dumps(evidence,ensure_ascii=False),stamp,stamp))


def activity(c,src,row,city):
    from student import save_event,key,hold,json_quote
    url=src['url']
    ident=key('oncef',url,row['id'])
    sub=row.get('subtype') or ''
    audience=row.get('audience') or ''
    labels={s.strip().casefold() for s in sub.split(',')}
    category=('Charlas' if labels<={'charla','mesa redonda','conferencia','coloquio'}
              else 'Talleres' if labels=={'taller'} else None)
    if (not city or row.get('format')!='Presencial' or not category
            or not all(a.strip().startswith('Para centros educativos') for a in audience.split(','))
            or not LEVEL.search(audience) or CANCEL.search(row.get('description') or '')):
        if c.execute("SELECT 1 FROM events WHERE id=? AND status='active'",(ident,)).fetchone():
            rastreo.review_status(c,url,None,ident=ident,reason='school_listing_changed')
        return
    title=row['title'].strip()
    item=dict(name=title,type=category,city=city,url=url,access='school')
    evidence={k:row[k] for k in ('id','title','city','province','format','subtype','audience')}
    fields={'name':(title,title),'type':(category,sub),'city':(city,row['city']),
            'eligibility':('audience',audience),'access':('school',audience)}
    try:
        for field in ('start','end'):
            raw=row.get(field+'_date')
            if field=='end' and not raw:continue
            day=datetime.strptime(raw,'%d/%m/%Y').date().isoformat()
            evidence[field+'_date']=raw
            item[field]=day
            fields[field]=(day,raw)
            hour=row.get(field+'_time')
            if hour:
                clock=datetime.strptime(hour,'%H:%M:%S').time().isoformat()
                evidence[field+'_time']=hour
                item[field+'At']=day+'T'+clock
                fields[field+'At']=(item[field+'At'],hour)
        if item.get('end',item['start'])<item['start']:raise ValueError
    except (ValueError,TypeError):
        hold(c,'event',url,'invalid_school_date',dict(id=ident))
        return
    if item.get('end',item['start'])<str(descubrir.today()):return
    if item.get('endAt') and item.get('startAt') and item['endAt']<item['startAt']:
        hold(c,'event',url,'invalid_school_date',dict(id=ident))
        return
    # Proyección de los campos del registro estructurado, sin copiar correos o domicilios.
    doc=url,json.dumps(evidence,ensure_ascii=False),'oncefebreroCentersData.centers[id='+str(row['id'])+']'
    fields={k:(v,json_quote(doc[1],q)) for k,(v,q) in fields.items()}
    link=(src['_channel'],src['anchor'],'a[href]')
    save_event(c,ident,item,None,doc,fields,reschedule=True,
               extra_proofs=[(link,'listing',url,src['anchor'])])


def known(c):
    return {r[0] for r in c.execute('SELECT DISTINCT title_key FROM school_announcements')}


def metrics(c,previous):
    rows=c.execute("""SELECT s.title_key,s.is_ai,m.id,m.region FROM school_announcements s
        JOIN municipalities m ON s.municipality_id=m.id WHERE current=1
        AND datetime(s.checked_at)>=datetime('now','-7 days')""").fetchall()
    titles={r[0] for r in rows}
    ai={r[0] for r in rows if r[1]}
    return dict(anuncios=len(rows),titulos=len(titles),titulos_ia=len(ai),nuevos=len(titles-previous),
                nuevos_ia=len(ai-previous),municipios=len({(r[2],r[3]) for r in rows}),
                anuncios_por_territorio=dict(Counter(r[3] for r in rows)))
