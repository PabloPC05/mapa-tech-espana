"""Convocatorias recurrentes en páginas acreditadas. Sin inferencias de calendario.

Cada lectura produce datos y citas juntos. A igualdad de edición se acepta en la
primera lectura una corrección inequívoca de la misma fuente, también en prosa.
Dos fechas incompatibles, una retirada expresa o pérdida de elegibilidad apartan
la ficha hasta la próxima lectura concluyente. Una caída de red no la modifica.
"""
from dataclasses import dataclass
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


class Conflict(ValueError):
    """La fuente contradice la versión activa."""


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
                name.fullmatch(re.sub(r'\s+20\d\d$','',title.strip()))):continue
            if row.get('@type')=='EventSeries':continue
            state=str(row.get('eventStatus','EventScheduled')).split('/')[-1]
            if not row.get('startDate'):
                if state in ('EventCancelled','EventPostponed'):raise Conflict('event_unconfirmed')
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
    r'edició anterior|arquivo|archivo|archive|anuncio|resultados|\b(?:reto|fase)\s*$',re.I)
TENTATIVE=re.compile(r'provisional|tentativ|pendiente|previst|estimad|'
                     r'per confirmar|por confirmar|to be confirmed|\btb[cd]\b|subject to change',re.I)
WITHDRAWN=re.compile(r'\b(?:evento|hackath[oó]n|edición|event) (?:ha sido |is |has been )?'
                     r'(?:cancelad[ao]|aplazad[ao]|pospuest[ao]|postponed|cancelled)\b|'
                     r'\b(?:nueva )?fecha (?:por confirmar|pendiente de confirmación)\b',re.I)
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


def prose(text):
    """No reutilizar el año del título, un pie de página o una noticia."""
    today=str(descubrir.today())
    for m in evidencia.RANGE.finditer(text):
        left,right=context(text,m)
        if EXCLUDE.search(left) or re.match(r'\s*[-–·:]?\s*(?:(?:fin|cierre|apertura) de (?:las )?inscrip|'
                                            r'registration deadline|publicación de|fecha límite)',right,re.I):continue
        try:a,b=evidencia.interval(m[0])
        except ValueError:continue
        if str(b)<today:continue
        if TENTATIVE.search(left) or TENTATIVE.match(right.strip(' ()·:-')):
            yield Dates(None,None,m[0],m[0])
        else:yield Dates(str(a),str(b),m[0])


def expected(text):
    for m in NO_YEAR.finditer(text):
        left,_=context(text,m)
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
            candidates.append(Dates(d.start,d.end,Markup(str(node),'meta description'),d.expected))
    # Las etiquetas ya se comprobaron en su propio contexto. No reinterpretar
    # el texto visible de <time itemprop=datePublished> como una celebración.
    excluded=soup.select('time,nav,footer,.news,.archive,.published,[itemprop=datePublished],[itemprop=dateModified]')
    if excluded:
        skip={id(node) for node in excluded}
        text=' '.join(' '.join(t for t in soup.strings if not any(id(p) in skip for p in t.parents)).split())
    if WITHDRAWN.search(text):raise Conflict('event_unconfirmed')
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
    r'\b(?:(?:solo|sólo|solamente|exclusivamente|únicamente|para|per a|diri[gx]id[oa]s? al?|adreçat a|'
    r'abiert[oa] a(?: todos)?|(?:evento|hackath[oó]n|reto) (?:en el )?que|'
    r'orientad[oa] a|obligatorio ser|requisito ser|debes ser|pueden participar|para que|'
    r'for|aimed at|brings together|must be|open to(?: all)?) (?:(?:los|las|el|els|les|a|un|una|college|university|high school) )?'
    +STUDENTS+r'|students only|student hackathon)\b',re.I)


# Un ambiente declarado universitario acredita el ámbito aunque se admita a más gente.
# Celebrarse en un campus o en una universidad no basta.
CROWD=r'(?:universitari[oa]s?|estudiantil(?:es)?|estudiantes|estudantes|estudantil|estudiants?|students?|university students)'
AMBIENCE=re.compile(
    r'\b(?:ambiente|ambient|atmosphere|público|públic|participantes|participants|asistentes|assistents|attendees)\b'
    r'(?: (?:será|serán|es|son|és|serà|seran|is|are|will be))?'
    r'(?: (?:mayoritariamente|principalmente|sobre todo|maioritariamente|principalment|majoritàriament|mostly|mainly|primarily))?'
    r' '+CROWD+r'\b',re.I)


def ambience(text):
    for m in AMBIENCE.finditer(text):
        left=re.split(r'[.;!?]',text[max(0,m.start()-70):m.start()])[-1]
        if not re.search(r'\bno\b|\bnot\b|\bsin\b|anterior|pasad[ao]|last year',left,re.I):return m[0]


def audience(text):
    if quote:=ambience(text):return quote
    if OPEN.search(text):return
    for m in AUDIENCE.finditer(text):
        left=re.split(r'[.;!?]',text[max(0,m.start()-70):m.start()])[-1]
        if re.search(r'descuent|descompte|discount|tarifa|entrada|beca|premio|no (?:es |está )?$|'
                     r'no es (?:exclusivo )?$|not |anterior|pasad[ao]',left,re.I):continue
        return m[0]


def eligibility(src,text,ld,name):
    if src.get('organization'):return 'organizer',name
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
    town=unique(dict(towns).items(),'ambiguous_location')
    if not town:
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


def extract(src,doc):
    from bs4 import BeautifulSoup
    url,text,soup=doc
    if soup is None:soup=BeautifulSoup(text,'html.parser')
    ld=structured(src,soup)
    match=title_pattern(src).search(text)
    if not match and not ld:raise ValueError('Nombre sin evidencia')
    name=match[0] if match else ld[0]['name']
    if match and len(name)<=len(src['name']) and src['name'] in text:name=src['name']
    name_quote=name if match else ld[1]
    scope=eligibility(src,text,ld,name_quote)
    dates=schedule(src,text,soup,ld)
    city,venue,where=location(src,text,soup,ld)
    target=src.get('public',url)
    link=Markup(url,'URL final')
    if ld and ld[0].get('url'):
        target=descubrir.public_url(ld[0]['url'],url)
        if not target:raise Conflict('invalid_url')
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


def identity(c,src,item,slot):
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
                      json_extract(payload,'$.session')=?""",(series,slot)).fetchall()
    if not year:
        # Si la fuente retira el año, no dejar en paralelo la fecha anterior.
        current=unique((r['id'] for r in rows if r['status']!='archived'),'ambiguous_edition')
        if current:return current
    for row in rows:
        if row['start'] and row['start'] in (item.get('start'),item.get('previousStart')):return row['id']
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
    previous=c.execute("""SELECT start,json_extract(payload,'$.session') FROM events
                          WHERE series_id=? AND start IS NOT NULL""",(src['series'],))
    by_day=dict(previous)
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


def ingest(c,src,doc):
    import student
    if src.get('reviewed'):
        try:
            _,found,automatic=extract(src,doc)
            usable='eligibility' in found and any(d.start for d in automatic)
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
        base,proofs,dates=extract(src,doc)
        readings=sessions(c,src,dates)
    except Conflict as exc:
        suspend(c,src,doc,str(exc))
        return
    if not dates:
        if src.get('series'):
            if 'eligibility' not in proofs:suspend(c,src,doc,'audience_unverified')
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
        if d.expected:
            item['expected']=d.expected
            fields['expected']=(d.expected,d.citation)
        try:ident=identity(c,src,item,slot)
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
        student.save_event(c,ident,item,src.get('organization'),doc,fields)


def trusted_change(c,old,item,org,doc,fields):
    """Exigir la fuente ya acreditada, o su redirección dentro del mismo sitio.

    Los canales pueden aportar la sesión completa como prueba estructurada.
    Otras fuentes conservan la revisión privada, sin reemplazar la ficha.
    """
    before=json.loads(old['payload'])
    if old['organization_id']!=org:return False
    trusted=c.execute("""SELECT source_url FROM evidence WHERE event_id=? AND field_path='eligibility'
                         ORDER BY id DESC LIMIT 1""",(old['id'],)).fetchone()
    if not trusted:return False
    if trusted[0]!=doc[0] and estilos.host(trusted[0])!=estilos.host(doc[0]):return False
    if isinstance(doc[2],str):return True
    if item.get('place',{}).get('venue') and before.get('place')!=item['place'] and 'place.venue' not in fields:
        return False
    for field in ('start','end','city','url'):
        if before.get(field)!=item.get(field) and item.get(field) and field not in fields:return False
    return True
