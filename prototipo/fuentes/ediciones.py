"""Convocatorias recurrentes en páginas acreditadas. Sin inferencias de calendario.

Cada lectura produce datos y citas juntos. A igualdad de edición se acepta en la
primera lectura una corrección inequívoca de la misma fuente, también en prosa.
Dos fechas incompatibles, una retirada expresa o pérdida de elegibilidad apartan
la ficha hasta la próxima lectura concluyente. Una caída de red no la modifica.
"""
from dataclasses import dataclass
from datetime import date, timedelta
from urllib.parse import urlsplit
import json
import re

import descubrir
import estilos
import evidencia
import geografia


@dataclass(frozen=True)
class Markup:
    raw: str
    selector: str


@dataclass(frozen=True)
class Dates:
    start: str | None
    end: str | None
    citation: str | Markup
    expected: str | None = None
    previous: str | None = None


class Conflict(ValueError):
    """La fuente contradice la versión activa."""


class Cancelled(Conflict):
    def __init__(self,citation,day=None):
        super().__init__('event_unconfirmed')
        self.citation,self.day=citation,day


def plain(node):
    return ' '.join(' '.join(node.stripped_strings).split())


def unique(values, reason):
    values=set(values)
    if len(values)>1:raise Conflict(reason)
    return next(iter(values),None)


def title_pattern(src):
    return re.compile(r'(?<!\w)(?:'+src.get('pattern',re.escape(src['name']))+r')(?!\w)',re.I)


def structured(src,soup):
    """Asociar los campos al mismo Event, nunca al primer evento de un índice."""
    name=title_pattern(src)
    candidates=[]
    for node in soup.select('script[type="application/ld+json"]'):
        raw=str(node.string or '')
        try:rows=descubrir.events(json.loads(raw))
        except ValueError:continue
        for row in rows:
            title=row.get('name')
            if not isinstance(title,str) or not (name.fullmatch(title.strip()) or
                name.fullmatch(series_name(title.strip()))):continue
            if row.get('@type')=='EventSeries':continue
            state=str(row.get('eventStatus','EventScheduled')).split('/')[-1]
            if state=='EventCancelled':
                day=descubrir.iso_day(row.get('startDate'))
                if day and day<str(descubrir.today()):continue
                raise Cancelled(Markup(raw,'Event '+title+'.eventStatus'),day)
            if not row.get('startDate'):
                if state=='EventPostponed':raise Conflict('event_unconfirmed')
                continue
            start=descubrir.iso_day(row['startDate'])
            end=descubrir.iso_day(row.get('endDate',row['startDate']))
            if not start or not end or end<start:raise Conflict('invalid_dates')
            if end<str(descubrir.today()):continue
            if state not in ('EventScheduled','EventRescheduled'):raise Conflict('event_unconfirmed')
            candidates.append((row,Markup(raw,'Event '+title),start,end))
    if len(candidates)>1:
        unique((json.dumps(x[0],sort_keys=True) for x in candidates),'ambiguous_event')
    if candidates:return candidates[0]


EXCLUDE=re.compile(
    r'inscri|rexistro|registro|registration|sign.up|applications?|deadline|solicitud|plazo|prazo|'
    r'publicad|publicació|published|actualizad|updated|noticia|news|datepublished|datemodified|'
    r'cancelad|cancelled|aplazad|adiad[ao]|postponed|anul·lat|reprogramado desde|antes del|'
    r'última edición|edici[oó]n(?:es)? (?:anterior|pasad)|past editions?|last year|previous edition|'
    r'edició anterior|arquivo|archivo|archive|anuncio|resultados|'
    r'\b(?:reto|fase|final pitch|pitch final|masterclass|entrega de proyectos|apply by)\s*:?\s*$',re.I)
TENTATIVE=re.compile(r'provisional|tentativ|pendiente|previst|estimad|'
                     r'per confirmar|por confirmar|to be confirmed|\btb[cd]\b|subject to change',re.I)
WITHDRAWN=(r'(?:\s+20\d\d)?\s+(?:(?:ha sido|queda|está|is|has been) )?'
           r'(?:se cancela|se aplaza|cancelad[ao]|aplazad[ao]|pospuest[ao]|postponed|cancelled|canceled)\b')
PAST=re.compile(r'\b(?:se celebró|tuvo lugar|se realizó|took place|was held|edición anterior|'
                r'pasad[ao]|last year|anteriormente|historial)\b',re.I)


def withdrawn(src,text):
    names=r'evento|hackath[oó]n|edición|event|'+re.escape(src.get('name') or 'evento')
    pattern=re.compile(r'\b(?:'+names+r')'+WITHDRAWN+
                       r'|\b(?:nueva )?fecha (?:por confirmar|pendiente de confirmación)\b',re.I)
    for m in pattern.finditer(text):
        left,right=context(text,m)
        if re.search(r'\b(?:si|if|cuando|caso|supuesto|política|condiciones|no|anterior|pasad[ao])\b',left,re.I):continue
        if re.match(r'\s*(?:si |en caso|if |(?:del?|al|hasta el) \d)',right,re.I):continue
        years=re.findall(r'\b20\d\d\b',m[0])
        if years and int(years[0])<descubrir.today().year:continue
        return m


CELEBRATION=re.compile(r'celebr|tendr[áa] lugar|terá lugar|tindrà lloc|takes? place|'
                       r'event dates?|fecha(?:s)?(?: del evento)?\s*:|gran final|hackath[oó]n',re.I)
APPROX=re.compile(r'\b'+evidencia.MONTH+evidencia.YEAR_LINK+evidencia.YEAR+r'\b',re.I)
NO_YEAR=re.compile(r'\b(?:'+evidencia.DAY+r'(?:'+evidencia.LINK+evidencia.DAY+r')?'+
                   evidencia.DE+evidencia.MONTH+r')(?!'+evidencia.YEAR_LINK+evidencia.YEAR+r')',re.I)


def context(text,m):
    left=re.split(r'[.!?;\n]',text[max(0,m.start()-110):m.start()])[-1]
    right=re.split(r'[.!?;\n]',text[m.end():m.end()+45])[0]
    # En texto aplanado puede haber dos rótulos seguidos.
    labels=list(re.finditer(r'inscri\w*|registration|deadline|fecha(?:s)?\s*:|celebr\w*|event dates?',left,re.I))
    if len(labels)>1 and CELEBRATION.search(labels[-1][0]) and not TENTATIVE.search(left):
        left=left[labels[-1].start():]
    return left,right


DAY_LIST=(r'(?<!\w)(?P<days>\d{1,2}(?:,\s*\d{1,2})+(?:\s+(?:y|e|i|and)\s+\d{1,2})?)'
                    +evidencia.DE+evidencia.MONTH+evidencia.YEAR_LINK+evidencia.YEAR+r'\b')
START_END=(r'\b(?:inicio|start)\s*:\s*(?P<start>'+evidencia.DM+evidencia.YEAR_LINK+evidencia.YEAR+
                     r')(?:\s+\d\d?:\d\d)?\s+(?:final|fin|end)\s*:\s*(?P<end>'+
                     evidencia.DM+evidencia.YEAR_LINK+evidencia.YEAR+r')\b')
INTERVAL=re.compile("|".join((DAY_LIST,START_END,evidencia.RANGE.pattern)),re.I)


def intervals(text):
    """Consumir listas enteras. Nunca aceptar solo «26 y 27» de «25, 26 y 27»."""
    for m in INTERVAL.finditer(text):
        try:
            if m['start']:
                a,b=evidencia.interval(m['start'])[0],evidencia.interval(m['end'])[0]
                if not 0<=(b-a).days<=30:continue
            elif m['days']:
                days=list(map(int,re.findall(r'\d+',m['days'])))
                if days!=list(range(days[0],days[-1]+1)):continue
                month=re.search(evidencia.MONTH,m[0],re.I)[0].lower().rstrip('.')
                a=date(int(m[0][-4:]),evidencia.MONTHS[month],days[0])
                b=a.replace(day=days[-1])
            else:a,b=evidencia.interval(m[0])
        except ValueError:continue
        yield m,a,b


def prose(text):
    """No reutilizar el año del título, un pie de página o una noticia."""
    today=str(descubrir.today())
    for m,a,b in intervals(text):
        left,right=context(text,m)
        if PAST.search(left):continue
        if EXCLUDE.search(left) or re.match(r'\s*[-–·:]?\s*(?:(?:fin|cierre|apertura) de (?:las )?inscrip|'
                                            r'registration deadline|publicación de|fecha límite)',right,re.I):continue
        if str(b)<today:continue
        if TENTATIVE.search(left) or TENTATIVE.match(right.strip(' ()·:-')):
            yield Dates(None,None,m[0],m[0])
        elif a!=b and (change:=re.search(r'(?:cambia de fecha|cambio de fecha|se (?:traslada|aplaza|reprograma))\s*:?\s*$',left,re.I)):
            if len(re.findall(evidencia.YEAR,m[0]))==2 and re.search(r'\s+al?\s+',m[0],re.I):
                yield Dates(str(b),str(b),change[0]+m[0],previous=str(a))
        else:yield Dates(str(a),str(b),m[0])


def expected(text):
    for m in NO_YEAR.finditer(text):
        left,_=context(text,m)
        if PAST.search(left) or any(int(y)<descubrir.today().year for y in re.findall(r'\b20\d\d\b',left)):continue
        if not EXCLUDE.search(left) and (CELEBRATION.search(left) or re.search(r'date\W*$|fecha\W*$',left,re.I)):
            yield Dates(None,None,m[0],m[0]+' · Año por confirmar')
    for m in APPROX.finditer(text):
        left,_=context(text,m)
        if EXCLUDE.search(left) or re.search(r'\d\s+(?:de\s+)?$',left):continue
        if not (TENTATIVE.search(left) or re.search(r'pr[oó]ximamente|llega en|coming soon',left,re.I)):continue
        month=evidencia.MONTHS[m[0].split()[0].lower().rstrip('.')]
        year=m[0][-4:]
        if f'{year}-{month:02}' >= str(descubrir.today())[:7]:
            yield Dates(None,None,m[0],f'{descubrir.MONTHS[month-1]} de {year}')


def tags(soup,tag):
    """Fechas tipadas y <time> sin semántica de publicación o inscripción."""
    starts,ends,free=[],[],[]
    for node in soup.select(tag+'[datetime]' if tag=='time' else 'meta[content]'):
        field=str(node.get('itemprop') or node.get('property') or node.get('name') or '').lower()
        field=field.removeprefix('event:').replace('_','')
        if field in ('startdate','starttime'):target=starts
        elif field in ('enddate','endtime'):target=ends
        elif tag=='time' and not field:target=free
        else:continue
        if tag=='time':
            block=node.parent
            label=' '.join(node.get('class',[]))+' '+' '.join(block.get('class',[]))
            before=' '.join(x.get_text(' ',strip=True) for x in reversed(list(node.previous_siblings)))
            if EXCLUDE.search(label) or EXCLUDE.search(before[-80:]) or TENTATIVE.search(before[-80:]):continue
        value=descubrir.iso_day(node.get('datetime') or node.get('content'))
        if value:target.append((value,str(node)))
    if not starts and len(free)==2:
        times=soup.select('time[datetime]')
        if len(times)==2 and re.fullmatch(evidencia.LINK,str(times[0].next_sibling),re.I):
            starts,ends=free[:1],free[1:]
            free=[]
    first=unique((d for d,_ in starts),'ambiguous_dates')
    last=unique((d for d,_ in ends),'ambiguous_dates')
    if first:
        if last and last<first:raise Conflict('invalid_dates')
        if (last or first)>=str(descubrir.today()):
            yield Dates(first,last or first,Markup(' '.join(t for _,t in starts+ends),tag+' start/end'))
    for day,raw in free:
        if day>=str(descubrir.today()):yield Dates(day,day,Markup(raw,'time[datetime]'))


def schedule(src,text,soup,ld):
    # La retirada explícita prevalece incluso si quedan etiquetas o tablas antiguas.
    excluded=soup.select('time,nav,footer,.news,.archive,.published,[itemprop=datePublished],[itemprop=dateModified]')
    if excluded:
        skip={id(node) for node in excluded}
        text=' '.join(' '.join(t for t in soup.strings if not any(id(p) in skip for p in t.parents)).split())
    if m:=withdrawn(src,text):
        if re.search('cancel',m[0],re.I):raise Cancelled(m[0])
        raise Conflict('event_unconfirmed')
    if src.get('sessions')=='table':
        tables=[]
        for table in soup.select('table'):
            heading=table.find_previous_sibling()
            if not re.search('fechas|sesiones',plain(heading) if heading else '',re.I):continue
            rows=[]
            for tr in table.select('tr'):
                matches=list(evidencia.RANGE.finditer(plain(tr)))
                if not matches:continue
                if len(matches)!=1:raise Conflict('ambiguous_session')
                try:a,b=evidencia.interval(matches[0][0])
                except ValueError as exc:raise Conflict('invalid_dates') from exc
                rows.append(Dates(str(a),str(b),matches[0][0]))
            if rows:tables.append(rows)
        if not tables:return []
        if len(tables)!=1:raise Conflict('ambiguous_session')
        rows=sorted(tables[0],key=lambda d:d.start)
        if len({d.start for d in rows})!=len(rows):raise Conflict('ambiguous_session')
        return rows
    candidates=[]
    if ld:
        _,mark,a,b=ld
        candidates.append(Dates(a,b,Markup(mark.raw,mark.selector+'.startDate/endDate')))
    for tag in ('time','meta'):candidates.extend(tags(soup,tag))
    for node in soup.select('meta[name=description],meta[property="og:description"]'):
        for d in prose(node.get('content','')):
            candidates.append(Dates(d.start,d.end,Markup(str(node),'meta description'),d.expected,d.previous))
    candidates.extend(prose(text))
    confirmed=[d for d in candidates if d.start]
    if confirmed:
        unique(((d.start,d.end) for d in confirmed),'ambiguous_dates')
        if any(d.expected for d in candidates):raise Conflict('tentative_dates')
        return confirmed[:1]
    tentative=candidates or list(expected(text))
    unique((d.expected for d in tentative),'ambiguous_dates')
    return tentative[:1]


OPEN=re.compile(r'\b(?:abiert[ao]|abert[ao]|obert[ae]) (?:a|para) (?:(?:todos|todas)(?! (?:los |las )?estudiant)|'
                r'tothom|todo el mundo|cualquiera?|calquera|todo o mundo|todo el público)|'
                r'open to (?:anyone|all(?! (?:university |college )?students)|everyone)|'
                r'(?:cualquiera|cualquier persona) puede participar|no (?:es (?:necesario|obligatorio)|hace falta) ser estudiante',re.I)
STUDENTS=r'(?:estudiant(?:e|es|s)?|estudantes?|alumnado|alumn[oa]s?|alumnes|students?|universitari[oa]s)'
AUDIENCE=re.compile(
    r'\b(?:(?:quién puede participar(?: en [^?]{1,65})?\?\s*(?:cualquier |[–-]? ?jóvenes de \d+ a \d+ años: )?|'
    r'damos la bienvenida a (?:[\w-]+, ){1,4}|'
    r'(?:solo|sólo|solamente|exclusivamente|únicamente|para|per a|diri[gx]id[oa]s? al?|adreçat a|'
    r'abiert[oa] a(?: todos)?|(?:evento|hackath[oó]n|reto) (?:en el )?que|'
    r'orientad[oa] a|obligatorio ser|requisito ser|debes ser|pueden participar|para que|'
    r'busca|reunirá a|for|aimed at|brings together|must be|open to(?: all)?) (?:(?:los|las|el|els|les|a|un|una|college|university|high school) )?)'
    +STUDENTS+r'|students only|student hackathon|si estudias (?:bachillerato|FP|en la universidad))\b',re.I)


# Un ambiente declarado universitario acredita el ámbito aunque se admita a más gente.
# Celebrarse en un campus no basta fuera de la agenda de la propia universidad (agregadores.campus_open).
CROWD=r'(?:universitari[oa]s?|estudiantil(?:es)?|estudiantes|estudantes|estudantil|estudiants?|students?|university students)'
AMBIENCE=re.compile(
    r'\b(?:ambiente|ambient|atmosphere|público|públic|participantes|participants|asistentes|assistents|attendees)\b'
    r'(?: (?:será|serán|es|son|és|serà|seran|is|are|will be))?'
    r'(?: (?:mayoritariamente|principalmente|sobre todo|maioritariamente|principalment|majoritàriament|mostly|mainly|primarily))?'
    r' '+CROWD+r'\b',re.I)


def ambience(text):
    for m in AMBIENCE.finditer(text):
        left=re.split(r'[.;!?]',text[max(0,m.start()-70):m.start()])[-1]
        if not re.search(r'\bno\b|\bnot\b|\bsin\b|anterior|pasad[ao]|last year|descuent|descompte|discount|'
                         r'tarifa|entrada|beca|premio|tickets?|scholarship',left,re.I):return m[0]


def audience(text):
    if quote:=ambience(text):return quote
    if OPEN.search(text):return
    for m in AUDIENCE.finditer(text):
        left=re.split(r'[.;!?]',text[max(0,m.start()-70):m.start()])[-1]
        if re.search(r'descuent|descompte|discount|tarifa|entrada|beca|premio|criterios distintos|información |no (?:es |está )?$|'
                     r'no es (?:exclusivo )?$|not |anterior|pasad[ao]',left,re.I):continue
        return m[0]


def eligibility(src,text,ld,name):
    if src.get('organization'):return 'organizer',src.get('_org_quote',name)
    if quote:=ambience(text):return 'audience',quote
    if OPEN.search(text):return
    if ld:
        row,mark,*_=ld
        description=str(row.get('description') or '')
        if OPEN.search(description):return
        target=row.get('audience')
        if isinstance(target,dict):target=target.get('audienceType')
        if isinstance(target,str) and re.fullmatch(STUDENTS,target,re.I):
            return 'audience',Markup(mark.raw,mark.selector+'.audience')
        if audience(description):return 'audience',Markup(mark.raw,mark.selector+'.description')
    if quote:=audience(text):return 'audience',quote


def location(src,text,soup,ld):
    if ld and ld[0].get('location'):
        row,mark,*_=ld
        places=row['location']
        if isinstance(places,list) and len(places)>1:raise Conflict('ambiguous_location')
        city,place=geografia.event_place(row)
        if not city:raise Conflict('unverified_location')
        venue=place.get('name')
        if not isinstance(venue,str) or not descubrir.specific_venue(venue,city):venue=None
        return city,venue,Markup(mark.raw,mark.selector+'.location')
    towns=[]
    for m in re.finditer(r'\b(?:se celebra(?:rá)?|tendrá lugar|terá lugar|tindrà lloc|takes place) '
                         r'(?:en|a|in) ([^.,;·|\n]{2,45}?)(?= (?:del?|el|on) |[.,;·|]|$)',text,re.I):
        if city:=geografia.CITY_KEYS.get(estilos.norm(m[1])):towns.append((city,m[1]))
    for m in re.finditer(r'\b(?:ciudad|municipio|city|cidade|ciutat|localidad|presencial)\s*[:,]\s*'
                         r'([^.,;·|\n]{2,55})',text,re.I):
        if city:=geografia.CITY_KEYS.get(estilos.norm(m[1])):towns.append((city,m[1]))
    for m in re.finditer(r'\b(?:lugar|sede|venue|ubicación)\s*:\s*[^.,;|]{2,65},\s*'
                         r'([^.,;·|\n]{2,45})',text,re.I):
        if city:=geografia.CITY_KEYS.get(estilos.norm(m[1])):towns.append((city,m[1]))
    if not towns:
        # Descriptores junto a la fecha o el formato. Una mención en el pie no fija la sede.
        for m in re.finditer(r'\b(?:presencial\s*[·:–-]|hosted in|hackathon in|20\d\d\s*[·/])\s*'
                             r'([^.,;·|\n]{2,45}?)(?= (?:by|on|hackathon)\b|[.,;·|—]|$)',text,re.I):
            if city:=geografia.CITY_KEYS.get(estilos.norm(m[1])):towns.append((city,m[1]))
        for m in re.finditer(r'\b20\d\d\s+([^.,;·|\n]{2,45}?)\s+—\s+',text):
            if city:=geografia.CITY_KEYS.get(estilos.norm(m[1])):towns.append((city,m[1]))
    town=unique(dict(towns).items(),'ambiguous_location')
    if not town:
        for node in soup.select('meta[name=description],meta[property="og:description"]'):
            for m in re.finditer(r'\b(?:hackathon (?:in|en)|20\d\d en) ([^.,;·|]{2,45}?)(?= (?:on|del) |[.,;·|]|$)',
                                 node.get('content',''),re.I):
                if city:=geografia.CITY_KEYS.get(estilos.norm(m[1])):
                    towns.append((city,Markup(str(node),'meta description')))
        town=unique(dict(towns).items(),'ambiguous_location')
    if not town and src.get('_tracked')!='discovered':
        for hint in (src.get('locality'),src.get('city')):
            if not hint:continue
            if m:=re.search(r'(?<!\w)'+re.escape(hint)+r'(?!\w)',text,re.I):
                town=(src['city'],m[0])
                break
    if not town:
        for m in re.finditer(r'\b(?:en|in|a) ([^.,;·|\n]{2,45}?)(?= (?:del?|el|on) |[.,;·|]|$)',text,re.I):
            if city:=geografia.CITY_KEYS.get(estilos.norm(m[1])):towns.append((city,m[1]))
        town=unique(towns,'ambiguous_location')
    if not town:raise Conflict('unverified_location')
    city,quote=town
    if isinstance(quote,Markup):return city,None,quote
    venues=[]
    for m in re.finditer(r'\{(Edificio [^,|}]+), en '+re.escape(quote)+r'[|}]',text,re.I):
        venues.append(m[1])
    for node in soup.select('a[href*="maps."], [itemprop="location"], [itemprop="address"]'):
        label=plain(node)
        if quote in label and len(label)<130 and descubrir.specific_venue(label,city):venues.append(label)
    for m in re.finditer(r'(?:\b(?:sede|lugar|venue|recinto|ubicación|localización|lloc)\s*:\s*|'
                         r'(?:tendrá lugar|se celebrará|se celebra|terá lugar|tindrà lloc) en (?:la |el )?\{?)'
                         r'([^.,;|}\n·]{3,110}?)(?=\s+(?:en |el |del |los |\d)|[.,;|}\n·]|$)',text,re.I):
        label=m[1].strip()
        if descubrir.specific_venue(label,city) and not re.search(r'\d{4}|por confirmar',label,re.I):venues.append(label)
    venue=unique(venues,'ambiguous_venue')
    return city,venue,quote


SIGNUP=re.compile(r'\b(?:pre)?inscri|\b(?:pre)?inscr[íi]b|regist(?:er|ro|ration)|sign[- ]?up|'
                  r'apply now|ap[uú]ntate|an[oó]tate|formulari d.inscripci',re.I)
STATUS=[
    ('soldout',r'plazas agotadas|sold out|places exhaurides'),
    ('closed',r'(?:inscripci\w*|registro|registration|lista de espera)(?: (?:is|están?|ya|y la lista de espera))? (?:cerrad\w*|pechad\w*|tancad\w*|closed)'),
    ('waitlist',r'lista de espera abierta|join (?:the )?waitlist'),
    ('preregistration',r'preinscr[íi]bete|preinscripción abierta'),
    ('open',r'(?:inscripci\w*|registro|registration)(?: (?:is|están?|ya))? (?:abiert\w*|abert\w*|obert\w*|open)'),
]


def signup(url,text,soup,ld):
    data={}
    if ld:
        row,mark,*_=ld
        for key,value in descubrir.registration(row,url).items():
            if key!='source':data[key]=(value,Markup(mark.raw,mark.selector+' registration'))
    if 'url' not in data:
        links={}
        scope=soup.select_one('.itemFullText') or soup
        for node in scope.select('a[href]'):
            if node.find_parent(['nav','footer']) or node['href'].startswith('#'):continue
            if not SIGNUP.search(plain(node)+' '+node['href']):continue
            target=descubrir.public_url(node['href'],url)
            if target:links[target]=Markup(str(node),'a[href]')
        if len(links)==1:
            target,mark=next(iter(links.items()))
            data['url']=(target,mark)
    if 'status' not in data:
        for state,pattern in STATUS:
            if m:=re.search(pattern,text,re.I):
                data['status']=(state,m[0])
                break
    return data


def extract(src,doc,parsed=None):
    from bs4 import BeautifulSoup
    url,text,soup=doc
    if soup is None:soup=BeautifulSoup(text,'html.parser')
    ld=parsed[0] if parsed else structured(src,soup)
    match=title_pattern(src).search(text)
    if not match and not ld:raise ValueError('Nombre sin evidencia')
    name=match[0] if match else ld[0]['name']
    if match and len(name)<=len(src['name']) and src['name'] in text:name=src['name']
    name_quote=name if match else ld[1]
    scope=eligibility(src,text,ld,name_quote)
    dates=parsed[1] if parsed else schedule(src,text,soup,ld)
    city,venue,where=location(src,text,soup,ld)
    target=src.get('public',url)
    link=Markup(url,'URL final')
    if ld and ld[0].get('url'):
        target=descubrir.public_url(ld[0]['url'],url)
        if not target:raise Conflict('invalid_url')
        if src.get('_tracked') and estilos.host(target).removeprefix('www.')!=estilos.host(url).removeprefix('www.'):
            raise Conflict('invalid_url')
        link=Markup(ld[1].raw,ld[1].selector+'.url')
    elif target!=url:link=Markup(url,'Origen público de la fuente')
    elif canonical:=soup.select_one('link[rel=canonical][href]'):
        candidate=descubrir.public_url(canonical['href'],url)
        if candidate and estilos.host(candidate)==estilos.host(url):
            target=candidate
            link=Markup(str(canonical),'link[rel=canonical][href]')
    item=dict(name=name,url=target,city=city,type=src.get('type','Hackathons'))
    fields=dict(name=(name,name_quote),city=(city,where),url=(target,link))
    if scope:fields['eligibility']=scope
    if venue:
        item['place']=dict(venue=venue,source=url)
        fields['place.venue']=(venue,where if isinstance(where,Markup) else venue)
    for key,(value,citation) in signup(url,text,soup,ld).items():
        item.setdefault('registration',dict(source=url))[key]=value
        fields['registration.'+key]=(value,citation)
    if src.get('series')=='impacthon' and 'Organizado por OSIX Tech' in text:
        item.update(osixAction=True,organizer='OSIX Tech')
        fields['organizer']=('OSIX Tech','Organizado por OSIX Tech')
    if ld and str(ld[0].get('eventStatus')).endswith('EventRescheduled'):
        if previous:=descubrir.iso_day(ld[0].get('previousStartDate')):
            item['previousStart']=previous
            fields['previousStart']=(previous,ld[1])
    return item,fields,dates


def identity(c,src,item,slot,correction=False):
    """Serie anual + sesión estable. «published» solo conserva enlaces antiguos.

    El año identifica la edición, nunca completa una fecha. Una reprogramación
    con previousStartDate puede cruzar el año. Al concretar una previsión sin
    año se reutiliza el ID una vez, sin absorber las ediciones posteriores.
    """
    import student
    if not src.get('series'):return src['id']
    series=src['series']
    year=re.search(r'\b20\d\d\b',item.get('start') or item.get('expected',''))
    edition=year[0] if year else 'undated'
    item.update(seriesId=series,session=slot)
    published=src.get('published',{})
    known=published.get(edition,[])
    fallback=published.get('undated',[])
    rows=c.execute("""SELECT id,start,payload,status FROM events WHERE series_id=? AND
                      coalesce(json_extract(payload,'$.session'),0)=?""",(series,slot)).fetchall()
    if not year:
        # Si la fuente retira el año, no dejar en paralelo la fecha anterior.
        current=unique((r['id'] for r in rows if r['status']!='archived'),'ambiguous_edition')
        if current:return current
    for row in rows:
        if row['start'] and row['start'] in (item.get('start'),item.get('previousStart')):return row['id']
    if correction:
        active=unique((r['id'] for r in rows if r['status']=='active'),'ambiguous_edition')
        if active:return active
    if slot<len(known):return known[slot]
    for row in rows:
        before=json.loads(row['payload'])
        if edition in (row['start'] or before.get('expected','')):return row['id']
        if not row['start'] and not re.search(r'\b20\d\d\b',before.get('expected','')):return row['id']
    if slot<len(fallback):
        old=c.execute('SELECT start FROM events WHERE id=?',(fallback[slot],)).fetchone()
        if not old or not old[0] or old[0][:4]==edition:return fallback[slot]
    return student.key('series',series,edition,slot)


def suspend(c,src,doc,reason,only=None):
    """Retirar una fecha contradicha sin borrar historia ni cambiar verified_at."""
    import student
    src['_status']='conflict'
    ids=[i for group in src.get('published',{}).values() for i in group]
    if src.get('id'):ids.append(src['id'])
    ids.extend(row[0] for row in c.execute('SELECT id FROM events WHERE series_id=?',(src.get('series'),)))
    for ident in ({only} if only else set(ids)):
        c.execute("""UPDATE events SET status='quarantine',status_reason=?,checked=?
                     WHERE id=? AND status='active'""",(reason,student.now(),ident))
    student.hold(c,'event',doc[0],reason,dict(series=src.get('series'),name=src['name']))


def sessions(c,src,dates):
    """Una tabla puede dejar de mostrar la sesión que ya se ha celebrado."""
    if src.get('sessions')!='table':return list(enumerate(dates))
    slots={}
    # Las fichas anteriores a las series no guardaban la sesión. La da su enlace publicado.
    slot={ident:n for ids in src.get('published',{}).values() for n,ident in enumerate(ids)}
    previous=c.execute("""SELECT id,start,json_extract(payload,'$.session') FROM events
                          WHERE series_id=? AND start IS NOT NULL""",(src['series'],))
    by_day={start:n for ident,start,saved in previous
            if (n:=slot.get(ident) if saved is None else saved) is not None}
    for d in dates:
        year=d.start[:4]
        group=slots.setdefault(year,[])
        group.append(d)
    result=[]
    for year,group in slots.items():
        known=src.get('published',{}).get(year,[])
        assigned={d:by_day[d.start] for d in group if d.start in by_day}
        free=set(range(max(len(known),len(group))))-set(assigned.values())
        missing=[d for d in group if d not in assigned]
        if missing and len(free)!=len(missing):raise Conflict('ambiguous_session')
        assigned.update(zip(missing,sorted(free)))
        result.extend((assigned[d],d) for d in group)
    return result


def reviewed(src,doc):
    """Citas que aportó una persona cuando las reglas no bastan. Deben seguir en la página."""
    url,text,_=doc
    if not all(src[k] in text for k in ('name','quote','city','dates')):raise Conflict('review_outdated')
    a,b=evidencia.interval(src['dates'])
    item=dict(name=src['name'],url=url,city=src['city'],type=src['type'])
    fields=dict(name=(src['name'],src['name']),city=(src['city'],src['city']),url=(url,Markup(url,'URL final')),
                eligibility=('audience',src['quote']))
    return item,fields,[Dates(str(a),str(b),src['dates'])]


def dates_missing(c,src,doc):
    """Un segundo documento válido sin fecha invalida la fecha anunciada."""
    import student
    for row in c.execute("""SELECT id,status_reason FROM events WHERE series_id=? AND status='active'
            AND end>=?""",(src['series'],str(descubrir.today()))).fetchall():
        if row['status_reason']=='dates_missing':
            suspend(c,src,doc,'dates_removed',row['id'])
        else:
            c.execute("UPDATE events SET status_reason='dates_missing',checked=? WHERE id=?",
                      (student.now(),row['id']))


def new_conflict(c,src,doc):
    """La revisión cubre las fechas ya visibles al aprobar, nunca otras añadidas después."""
    old=c.execute("""SELECT body FROM evidence JOIN documents ON digest=document_sha256
                     WHERE event_id=? AND field_path='start' AND method='literal'
                     ORDER BY evidence.id DESC LIMIT 1""",(src['id'],)).fetchone()
    if not old:return False
    def dates(text):return {(d.start,d.end) for d in prose(text) if d.start}
    return bool(dates(doc[1])-dates(old[0]))


def ingest(c,src,doc,parsed=None):
    import student
    if src.get('reviewed'):
        try:
            _,found,automatic=extract(src,doc)
            usable='eligibility' in found and any(d.start for d in automatic)
        except Conflict as exc:
            if str(exc)=='event_unconfirmed' or str(exc)=='ambiguous_dates' and new_conflict(c,src,doc):
                suspend(c,src,doc,str(exc))
                return
            usable=False
        except ValueError:usable=False
        if not usable:
            try:item,fields,(d,)=reviewed(src,doc)
            except Conflict as exc:
                suspend(c,src,doc,str(exc))
                return
            if d.end<str(descubrir.today()):return
            item.update(start=d.start,end=d.end)
            fields.update(start=(d.start,d.citation),end=(d.end,d.citation))
            student.save_event(c,src['id'],item,None,doc,fields)
            return
    try:
        base,proofs,dates=extract(src,doc,parsed)
        readings=sessions(c,src,dates)
    except Conflict as exc:
        suspend(c,src,doc,str(exc))
        return
    if not dates:
        if src.get('series'):
            dates_missing(c,src,doc)
            return
        readings=[(0,Dates(None,None,''))]
    if not any(d.start for _,d in readings):
        # Último recurso opcional. Solo deja una sugerencia en revisión.
        evidencia.analyze(c,doc[1],'event')
    for slot,d in readings:
        if d.end and d.end<str(descubrir.today()):continue
        item=dict(base,start=d.start,end=d.end)
        fields=dict(proofs)
        if d.start:
            fields.update(start=(d.start,d.citation),end=(d.end,d.citation))
        if d.previous:
            item['previousStart']=d.previous
            fields['previousStart']=(d.previous,d.citation)
        if d.expected:
            item['expected']=d.expected
            fields['expected']=(d.expected,d.citation)
        correction=isinstance(d.citation,str) and d.start and re.search(
            r'\b(?:nueva fecha|se (?:aplaza|traslada|reprograma)|reprogramad[ao])\s*:?\s*(?:al |para el |el )?'
            +re.escape(d.citation),doc[1],re.I)
        try:ident=identity(c,src,item,slot,correction)
        except Conflict as exc:
            suspend(c,src,doc,str(exc))
            continue
        if 'eligibility' not in fields:
            # Una edición ya enlazada conserva su ID incluso si pierde el ámbito.
            if any(ident in ids for ids in src.get('published',{}).values()):
                import seguimiento
                if not c.execute('SELECT 1 FROM events WHERE id=?',(ident,)).fetchone():
                    seguimiento.put(c,dict(item,id=ident),checked=student.now())
                    c.execute("UPDATE events SET series_id=?,status='quarantine',status_reason='audience_unverified' WHERE id=?",
                              (src['series'],ident))
                for field,(value,quote) in fields.items():
                    student.proof(c,'event',ident,doc,field,value,quote)
            suspend(c,src,doc,'audience_unverified',ident)
            continue
        link=src.get('_link')
        if not student.save_event(c,ident,item,src.get('organization'),doc,fields,continuity=link):continue
        if src.get('_tracked'):
            src['_status']='active'
            if link:
                origin,target,anchor=link
                proof=student.proof(c,'event',ident,(origin,'',None),'editionLink',target,anchor)
                c.execute("""INSERT OR IGNORE INTO revision_evidence SELECT max(id),? FROM revisions
                             WHERE event_id=? AND actor='student'""",(proof,ident))
            c.execute("""UPDATE event_series SET city=?,edition_url=?,
                root_url=CASE WHEN ? THEN ? ELSE root_url END WHERE id=?""",
                (item['city'],doc[0],estilos.host(src['url'])!=estilos.host(doc[0]),doc[0],src['series']))


def trusted_change(c,old,item,org,doc,fields,continuity=None):
    """Exigir la fuente ya acreditada, o su redirección dentro del mismo sitio.

    Los canales pueden aportar la sesión completa como prueba estructurada.
    Otras fuentes conservan la revisión privada, sin reemplazar la ficha.
    """
    before=json.loads(old['payload'])
    if old['organization_id']!=org:return False
    trusted=c.execute("""SELECT source_url FROM evidence WHERE event_id=? AND field_path='eligibility'
                         ORDER BY id DESC LIMIT 1""",(old['id'],)).fetchone()
    if not trusted:return False
    if trusted[0]!=doc[0] and estilos.host(trusted[0])!=estilos.host(doc[0]):
        # La primera evidencia puede venir de un calendario que enlazaba la ficha.
        if not old['series_id'] or old['series_id']!=item.get('seriesId'):return False
        if old['source_url']!=doc[0]:
            if not continuity:return False
            origin,target,_=continuity
            if estilos.host(origin)!=estilos.host(old['source_url']) or estilos.host(target)!=estilos.host(doc[0]):
                return False
    if isinstance(doc[2],str):return True
    if item.get('place',{}).get('venue') and before.get('place')!=item['place'] and 'place.venue' not in fields:
        return False
    for field in ('start','end','city','url'):
        if before.get(field)!=item.get(field) and item.get(field) and field not in fields:return False
    return True


# Seguimiento persistente. Las opciones de cada semilla incluyen las excepciones
# editoriales (IDs antiguos, tabla de sesiones, URL pública, patrón de título).
def setup(c):
    c.execute("""CREATE TABLE IF NOT EXISTS event_series(
        id TEXT PRIMARY KEY,root_url TEXT NOT NULL,edition_url TEXT,name TEXT NOT NULL,
        organization_id TEXT REFERENCES organizations,city TEXT,
        origin TEXT NOT NULL CHECK(origin IN ('seed','discovered')),
        checked_at TEXT,next_check_at TEXT,status TEXT NOT NULL DEFAULT 'pending',
        options TEXT NOT NULL CHECK(json_valid(options)))""")
    c.execute('CREATE INDEX IF NOT EXISTS series_due ON event_series(next_check_at)')
    c.execute('CREATE INDEX IF NOT EXISTS series_events ON events(series_id,start)')


PLATFORM=re.compile(r'(?:^|\.)(?:meetup\.com|lu\.ma|luma\.com|gdg\.community\.dev|'
                    r'eventbrite\.[a-z.]+|devpost\.com|mlh\.io|linkedin\.com|instagram\.com|'
                    r'bsky\.app|masto\.es|mastodon\.social|facebook\.com|forms\.gle|docs\.google\.com|dev\.events)$',re.I)
EDITION=r'(?:edici[oó]n|edició|edition)'
NUMBER=r'(?:[ivxl]+|\d{1,2}(?:[.ºª°]+|st|nd|rd|th)?)'
VERSION=r'(?:20\d\d|v\d{1,2}|'+NUMBER+r'\s*'+EDITION+'|'+EDITION+r'\s*(?:20\d\d|'+NUMBER+r'))'


def series_name(name):
    name=re.sub(r'^(?:(?:'+VERSION+r'|[IVX]{2,})[\s·:–—-]+)+','',name,flags=re.I)
    return re.sub(r'(?:[\s·:–—(-]+(?:'+VERSION+r'|[IVX]{2,})\)?)+$','',name,flags=re.I).strip()


def learn(c,ident):
    """Una convocatoria verificada puede provenir de cualquier adaptador."""
    import student
    row=c.execute("""SELECT * FROM events WHERE id=? AND verified_at IS NOT NULL
        AND NOT EXISTS(SELECT 1 FROM event_series WHERE id=events.series_id)
        AND (status='active' OR (status='archived' AND state='past'))
        AND EXISTS(SELECT 1 FROM evidence WHERE event_id=events.id AND field_path='eligibility')""",(ident,)).fetchone()
    if not row:return
    item=json.loads(row['payload'])
    url=row['source_url'].split('#')[0]
    try:domain=estilos.host(url)
    except ValueError:return
    if PLATFORM.search(domain) or item.get('occurrence') or item.get('sharedPage'):return
    name=series_name(row['name'])
    if len(estilos.norm(name))<4 or re.fullmatch(r'hackath?[oó]n|jornadas?|congreso|game jam',name,re.I):return
    if row['category'] in ('Talleres','Charlas','Meetups') or re.search(r'\b(?:taller|workshop|charla|seminario|webinar|meetup)\b',name,re.I):return
    if row['category'] not in ('Hackathons','CTF','Competiciones') and not re.search(
            r'\bhack\w+|\bctf\b|jornad[ae]s|congreso|conferencia|[a-z]thon\b|game jam',name,re.I):return
    # Retirar únicamente un segmento inequívoco de edición. Un dominio de
    # universidad puede alojar decenas de convocatorias sin relación entre sí.
    path=urlsplit(url).path
    if re.fullmatch(r'/(?:agenda|calendar|eventos?|events?|noticias?|news|blog|feed)/?',path,re.I):return
    if re.search(r'\.(?:ics|xml|rss|pdf)$|/wp-json/',path,re.I):return
    root=re.sub(r'/(?:20\d\d|edicion-20\d\d)/?(?:index\.html?)?$','/',url,flags=re.I)
    if root!=url and urlsplit(root).path=='/' and estilos.norm(name) not in estilos.norm(domain):
        root=url
    org=row['organization_id']
    matches=[s['id'] for s in c.execute("""SELECT id,name FROM event_series
        WHERE (root_url=? OR edition_url=?) AND organization_id IS ?""",(root,url,org))
        if estilos.norm(s['name'])==estilos.norm(name)]
    if len(matches)>1:return
    series=row['series_id'] or (matches[0] if matches else student.key('event-series',root.rstrip('/'),estilos.norm(name),org))
    c.execute("""INSERT OR IGNORE INTO event_series(id,root_url,edition_url,name,organization_id,city,origin,options)
        VALUES(?,?,?,?,?,?,'discovered',?)""",
        (series,root,url,name,org,item.get('city'),json.dumps(dict(type=row['category']))))
    c.execute('UPDATE events SET series_id=? WHERE id=?',(series,ident))


def seeds(c):
    for row in c.execute("SELECT id,options FROM event_series WHERE origin='seed'"):
        yield dict(json.loads(row['options']),series=row['id'])


def sources(c,config):
    """Importar cada clave una vez. Recuperar también altas anteriores a la migración."""
    for src in config['events']:
        if not src.get('series'):continue
        # Un directorio temporalmente caído puede no haber acreditado al organizador todavía.
        c.execute("""INSERT OR IGNORE INTO event_series(id,root_url,name,organization_id,city,origin,options)
            VALUES(?,?,?,(SELECT id FROM organizations WHERE id=?),?,'seed',?)""",
            (src['series'],src['url'],src['name'],src.get('organization'),src.get('city'),json.dumps(src)))
    for row in c.execute("""SELECT id FROM events WHERE verified_at IS NOT NULL
                             AND NOT EXISTS(SELECT 1 FROM event_series WHERE id=events.series_id)
                             AND (status='active' OR state='past')""").fetchall():
        learn(c,row[0])
    singles=[]
    reviews={}
    for src in config['events']:
        if src.get('series'):continue
        event=c.execute("""SELECT series_id,end FROM events WHERE id=? AND series_id IN
            (SELECT id FROM event_series)""",(src.get('id'),)).fetchone()
        if not event:singles.append(src)
        elif src.get('reviewed') and event['end'] and event['end']>=str(descubrir.today()):
            reviews[event['series_id']]=src
    config['events']=singles+list(seeds(c))
    import student,turnos
    due=[]
    # Fecha civil para aniversarios. Las ediciones publicadas se revisan
    # también por hora, con margen para recuperar una caída antes de 24 h.
    for row in c.execute("""SELECT * FROM event_series s WHERE next_check_at IS NULL OR next_check_at<=?
                            OR (julianday(?)-julianday(checked_at)>=CASE WHEN status='failed' THEN ? ELSE ? END
                                AND EXISTS(SELECT 1 FROM events e WHERE e.series_id=s.id AND e.status='active'))
                            ORDER BY checked_at,next_check_at,id""",
                         (str(descubrir.today()),student.now(),turnos.HOURS/24,turnos.window('convocatorias')/24)):
        src=json.loads(row['options'])
        src.update(series=row['id'],url=row['root_url'],name=row['name'],city=row['city'],
                   organization=row['organization_id'] or src.get('organization'),adapter='event',
                   _tracked=row['origin'],_edition=row['edition_url'])
        if row['id'] in reviews:
            src.update(reviews[row['id']])
        due.append(src)
    return singles+due


def schedule_read(c,src,doc):
    """El aniversario solo afecta al sondeo. No alimenta al extractor."""
    import student
    today=descubrir.today()
    last=c.execute('SELECT max(end) FROM events WHERE series_id=? AND verified_at IS NOT NULL',
                   (src['series'],)).fetchone()[0]
    days=1
    if last and last<str(today):
        age=(today-date.fromisoformat(last)).days
        phase=age%365
        if age<30:days=7
        elif phase>=335 or phase<15:days=2
        elif phase>=275:days=7
        elif phase>=210:days=21
        else:days=42
    status=src.get('_status','waiting')
    if isinstance(doc,Exception):
        status='failed'
        days=min(days,7)
    if status=='untrusted':days=30
    c.execute("""UPDATE event_series SET checked_at=?,next_check_at=?,status=?,
        organization_id=coalesce(organization_id,(SELECT id FROM organizations WHERE id=?)) WHERE id=?""",
        (student.now(),str(today+timedelta(days=days)),status,src.get('organization'),src['series']))


PARKED=re.compile(r'domain (?:name )?(?:is |has )?(?:for sale|parked|expired|available)|'
                  r'buy this domain|dominio (?:está |ha )?(?:en venta|caducado|expirado|aparcado)|'
                  r'comprar este dominio|sedo parking|parkingcrew|casino online|apuestas deportivas',re.I)
NEXT=re.compile(r'(?:nueva|pr[oó]xima|siguiente|actual|nueva web de la)\s+edici[oó]n|'
                r'(?:new|next|current) edition|nueva web|new website',re.I)


def official(src,doc,requested):
    """Una redirección fuera del sitio no acredita un traslado."""
    url,text,soup=doc
    if estilos.host(url).removeprefix('www.')!=estilos.host(requested).removeprefix('www.'):return False
    if PARKED.search(text):return False
    headings=soup.select('title,h1') if soup else []
    pattern=title_pattern(src)
    if any(pattern.search(plain(h)) for h in headings):return True
    if not headings and pattern.search(text[:160]):return True
    if soup:
        try:return bool(structured(src,soup))
        except Cancelled:return True
        except Conflict:return False
    return False


def edition_link(src,doc):
    url,_,soup=doc
    if not soup:return
    links={}
    for node in soup.select('a[href]'):
        href=descubrir.public_url(node['href'],url)
        if not href:continue
        href=href.split('#')[0]
        if href.rstrip('/')==url.rstrip('/') or PLATFORM.search(estilos.host(href)):continue
        label=plain(node) or node.get('aria-label','')
        if re.search(r'pasad|previous|anterior|archivo|archive|patrocin|sponsor|inscri|register',label,re.I):continue
        named=title_pattern(src).search(label)
        upcoming=NEXT.search(label)
        if not upcoming and not (named or re.search(EDITION,label,re.I) or re.fullmatch(r'20\d\d',label)):continue
        years=re.findall(r'\b20\d\d\b',label)
        if not upcoming and (len(years)!=1 or int(years[0])<descubrir.today().year):continue
        if estilos.host(href)!=estilos.host(url) and not (upcoming or named):continue
        links[href]=Markup(str(node),'a[href]')
    if len(links)>1:raise Conflict('ambiguous_link')
    return next(iter(links.items()),None)


def delegated(c,src):
    """La edición vigente la mantiene el canal o agregador que la verificó.

    Sus reglas leen datos que este extractor puede no reconocer. Hasta que acabe,
    la serie solo atiende a una cancelación expresa. Después busca la siguiente.
    Si nadie la ha verificado en una semana, la serie se hace cargo.
    """
    import student
    return src['_tracked']=='discovered' and c.execute("""SELECT 1 FROM events WHERE series_id=?
        AND status='active' AND end>=? AND json_extract(payload,'$.seriesId') IS NULL
        AND julianday(verified_at)>julianday(?)-7""",
        (src['series'],str(descubrir.today()),student.now())).fetchone()


def follow(c,src,doc):
    import student
    if not official(src,doc,src['url']):
        if PARKED.search(doc[1]):
            suspend(c,src,doc,'domain_parked')
        src['_status']='untrusted'
        return
    if src.get('reviewed'):
        ingest(c,src,doc)
        return
    if doc[2] is None:
        from bs4 import BeautifulSoup
        doc=doc[0],doc[1],BeautifulSoup(doc[1],'html.parser')
    try:
        # Una cancelación en la página de referencia tiene prioridad sobre los enlaces.
        try:
            ld=structured(src,doc[2]) if doc[2] else None
            dates=schedule(src,doc[1],doc[2],ld) if doc[2] else []
        except Cancelled:raise
        except Conflict:
            if delegated(c,src):return
            raise
        if delegated(c,src):
            src['_status']='active'
            return
        if not any(d.end and d.end>=str(descubrir.today()) for d in dates):
            link=edition_link(src,doc)
            current=src.get('_edition')
            if not link and current and current.rstrip('/')!=doc[0].rstrip('/') and c.execute(
                    """SELECT 1 FROM events WHERE series_id=? AND status='active' AND end>=?""",
                    (src['series'],str(descubrir.today()))).fetchone():
                link=(current,None)
            if link:
                target,anchor=link
                other=student.document(target)
                if not official(src,other,target):
                    src['_status']='untrusted'
                    return
                if anchor:src['_link']=(doc[0],target,anchor)
                doc=other
                src.pop('public',None)
                ld=structured(src,doc[2])
                dates=schedule(src,doc[1],doc[2],ld)
        if not dates:
            dates_missing(c,src,doc)
            return
        if src['_tracked']=='discovered' and src.get('organization'):
            # No trasladar sin prueba el organizador de la edición anterior.
            row=c.execute('SELECT name FROM organizations WHERE id=?',(src['organization'],)).fetchone()
            org=row[0] if row else ''
            party=ld[0].get('organizer') if ld else None
            if isinstance(party,dict):party=party.get('name')
            if org and party==org:src['_org_quote']=ld[1]
            elif org and (m:=re.search(r'\b(?:organiza(?:d[ao] por)?|organized by|hosted by)\s*:?\s*'
                                       +re.escape(org)+r'(?!\w)',doc[1],re.I)):src['_org_quote']=m[0]
            else:src['organization']=None
        ingest(c,src,doc,(ld,dates))
    except Cancelled as exc:
        rows=c.execute("""SELECT id FROM events WHERE series_id=? AND status='active'
            AND (? IS NULL OR start=?) AND (end IS NULL OR end>=?)""",
            (src['series'],exc.day,exc.day,str(descubrir.today()))).fetchall()
        if len(rows)!=1:
            src['_status']='conflict'
            student.hold(c,'event',doc[0],'ambiguous_cancellation',dict(series=src['series']))
            return
        ident=rows[0][0]
        student.proof(c,'event',ident,doc,'eventState','cancelled',exc.citation)
        stamp=student.now()
        c.execute("""UPDATE events SET state='cancelled',checked=?,verified_at=?,updated_at=?
                     WHERE id=?""",(stamp,stamp,stamp,ident))
        c.execute('DELETE FROM activity WHERE event_id=?',(ident,))
        src['_status']='cancelled'
    except Conflict as exc:
        suspend(c,src,doc,str(exc))
