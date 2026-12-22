"""Índices públicos de agendas universitarias. Un campus por sí solo no acredita público estudiantil."""
from datetime import timedelta
import json,re
from urllib.parse import urlsplit
from defusedxml import ElementTree
import descubrir,estilos,geografia,panorama,charlas

TOPIC=re.compile(r'\b(?:ctf|hacka(?:th|t)[oó]n|hackon|datath[oó]n|cybersecurity|ciberseguridad|game[ -]?jam|robotica|robótica|inteligencia[ -]artificial|ia[ -]generativa|machine[ -]learning|videojuegos?|software|python|arduino|impresi[oó]n[ -]3d|dise[nñ]o[ -]3d|realidad[ -]virtual|programaci[oó]n[ -](?:en|con|competitiva)|inform[aá]tica|emprendimiento[ -](?:universitario|estudiantil|tecnol[oó]gico))\b',re.I)
EXCLUDE=re.compile(r'\b(?:docencia|docentes?|profesorado|tesis|webinar|MOOC|virtuales|online|en[ -]l[ií]nea|a distancia)\b',re.I)
AUDIENCE=re.compile(r'\bentre los estudiantes de la universidad\b|\b(?:para (?:el |la )?alumnado de|diseñad[ao] para que los (?:jóvenes )?estudiantes de|adreça(?:t|da) (?:a |als )?estudiants|dirixi[dt][ao] (?:a |ao )?alumnado|dirigido a:\s*estudiantes|dirigida a:\s*estudiantes)\b|\b(?:dirigid[oa]s?|destinad[oa]s?|orientad[oa]s?|invitaci[oó]n|abiert[oa]s?)\s+a\s+(?:los\s+|las\s+|todos\s+los\s+|todas\s+las\s+|el\s+)?(?:estudiantes|alumn[oa]s|universitarios)|\b(?:destinatarios|público\s+objetivo|requisitos\s+de\s+participación)\s*[:·]?\s*(?:estudiantes|alumnado|alumnos)|\b(?:para\s+(?:estudiantes|alumnado|alumnos)\s+de|for\s+(?:university\s+|undergraduate\s+)?students)\b',re.I)
STUDENT_TEAMS=re.compile(r'\bequipos (?:formados |compuestos )?(?:de|por) estudiantes (?:deberán|participarán|resolverán|competirán|presentarán)\b',re.I)
AUDIENCE_REVISION=6
PATH=re.compile(r'/([0-9]+)/detail/[^/]+\.html')


def delegation(c,url,text):
    """Una delegación es el sujeto organizador. La frase no acredita el público."""
    match=re.search(r'\b(?:organiza(?:n|do por)?|organitza)\s*:?\s*(?:la\s+)?(delegación de estudiantes\b[^.;!\n]{0,130})',text,re.I)
    if not match:return None
    label=estilos.norm(match[1])
    if len(label)<=len('delegaciondeestudiantes'):return None
    rows=[r[0] for r in c.execute("SELECT id,name FROM organizations WHERE status='active'")
          if estilos.norm(r[1])==label]
    if len(rows)==1:return rows[0],match[0]
    from student import hold
    hold(c,'organization',url,'delegation_review',dict(quote=match[0]))


STUDENT_DIRECT=re.compile(
    r"\b(?:dirigi(?:ts?|des?|da)|adreça(?:ts?|des?|da)|destina(?:ts?|des?|da)) (?:a |als |a les )(?:alumnes|estudiants)\b|"
    r"\b(?:dirixid[ao]s?|destinad[ao]s?) (?:ao alumnado|ao estudantado|a estudantes)\b|"
    r"\b(?:para (?:o alumnado|estudantes) de|(?:unibertsitateko )?ikasleei zuzenduta(?:ko)?|ikasleentzat antolatuta(?:ko)?)\b|"
    r"\b(?:reúne|convoca|reunirá) a estudiantes de (?:las universidades|la universidad|grado|bachillerato)\b|"
    r"\b(?:dirigid[oa]s?|destinad[oa]s?) (?:al estudiantado|al alumnado) de\b",re.I)


def audience_match(value):
    match=AUDIENCE.search(value) or STUDENT_DIRECT.search(value) or STUDENT_TEAMS.search(value) or re.search(
        r"\b(?:designed (?:particularly )?for (?:master.s |undergraduate )?students|"
        r"(?:seminario|charla|ponencia) (?:pretende |busca )?acercar al alumnado de)\b", value, re.I)
    if not match:return
    left=' '.join(re.split(r'[.;!?]',value[:match.start()])[-1].split())
    if re.search(r'\b(?:premios?|entradas?|becas?|descuentos?|bonos?|tarifas?|ofertas?|precios?|discounts?|tickets?|prioridad|preferencia)\b.{0,48}$',left,re.I):return
    if re.search(r'\b(?:atractiv[oa]s?|interesante[s]?|[uú]til(?:es)?|beneficios[oa]s?|recomendables?|ideales?|inter[eé]s|oportunidad)\s*$',left,re.I):return
    # Los mentores y las aplicaciones profesionales no son destinatarios.
    clause=' '.join(re.split(r'[.;!?]',value[match.start():match.end()+160],1)[0].split())
    if re.search(r'\b(?:cualquier persona|todos los públicos|público (?:en )?general|públic general|anyone|everybody|everyone)\b',' '.join(value.split()),re.I):return
    if re.search(r'(?:[,/]|(?:\by\b|\bo\b|\band\b|\bor\b))\s*(?:(?:también |a |los |las |a los |a las )*)'
                 r'(?:profesionales|professionals?|empresas|trabajadores|(?:jóvenes |recién )?titulados|egresados|público|investigadores|investigadoras|docentes|profesores|profesorado|PDI|PAS|researchers|faculty)\b',clause,re.I):return
    return match


def index(c,src,doc):
    """Mantener la vigilancia de fichas activas aunque el sitemap ya no las enumere."""
    from student import each
    url,raw,_=doc
    domain=estilos.host(src['url'])
    if estilos.host(url)!=domain:raise ValueError('Cambio de agenda')
    from indices_web import unpack
    tree=ElementTree.fromstring(unpack(raw))
    if tree.tag.split('}')[-1]=='sitemapindex':
        # Una versión por agenda. No multiplicar cada convocatoria por sus traducciones.
        versions={}
        for node in tree.findall('./{*}sitemap/{*}loc'):
            child=(node.text or '').strip()
            if v:=re.fullmatch(r'https://'+re.escape(domain)+r'/sitemap_lang_(es|ca|eu|gl|en)\.xml',child):
                versions[v[1]]=child
        target=next((versions[k] for k in ('es','ca','gl','eu','en') if k in versions),None)
        if not target:raise ValueError('Índice de idiomas no reconocido')
        raw,final=estilos.fetch(target,binary=True)
        if final!=target:raise ValueError('Cambio de agenda de idioma')
        tree=ElementTree.fromstring(unpack(raw))
    if tree.tag.split('}')[-1]!='urlset':raise ValueError('Índice de agenda no reconocido')
    if src.get('network'):
        from red_nacional import listing_host
        domain=listing_host(domain,tree)
    prefix='https://'+domain+'/'
    active=[re.sub(r'/agenda/show_event/(\d+)/',r'/\1/detail/',r[0]) for r in c.execute(
        "SELECT DISTINCT source_url FROM events WHERE status='active' AND organization_id IS NULL AND source_url LIKE ?",
        (prefix+'%',))]
    active=[link for link in active if PATH.fullmatch(urlsplit(link).path)]
    checked=dict(c.execute("SELECT url,last_attempt FROM monitored WHERE kind='symposium_detail' AND url LIKE ?",(prefix+'%',)))
    links={}
    valid=0
    for node in tree.findall('./{*}url/{*}loc'):
        target=(node.text or '').strip()
        if not target.startswith(prefix):continue
        match=PATH.fullmatch(target[len(prefix)-1:])
        if not match:continue
        valid+=1
        if EXCLUDE.search(target):continue
        years=[int(n) for n in re.findall(r'(?<!\d)20\d{2}(?!\d)',target.split('/detail/',1)[1])]
        if years and max(years)<descubrir.today().year:continue
        links[target]=int(match[1])
    if not valid:raise ValueError('Sin fichas reconocibles en el índice')
    # Revisar las activas y rotar el presupuesto de exploración, empezando por las altas recientes.
    def priority(link):
        return checked.get(link,''),-links[link]
    # Reservar cupo para todas las disciplinas y rotar incluso los títulos sin tema.
    pool=sorted((u for u in links if u not in active),key=priority)
    strong=re.compile(r'estudiant|alumn|universitari|olimpiad|bachiller|concurso|congres|certamen|debate',re.I)
    budget=min(24,max(5,(len(pool)+39)//40))
    talks=[u for u in pool if charlas.navigation(u,'') and charlas.TALK.search(u.replace('-',' '))]
    learning=[u for u in pool if charlas.AI.search(u.replace('-',' '))]
    quota=budget//3 if budget>5 else 2
    due=list(dict.fromkeys([*[u for u in pool if strong.search(u)][:quota],
                            *[u for u in pool if TOPIC.search(u)][:quota],*pool]))[:budget]
    # Reservar lectura adicional de ponencias. Las fichas ya vistas rotan al final.
    due=list(dict.fromkeys([*due,*learning[:4],*talks[:4]]))
    # Reconsiderar solo fichas futuras aún enlazadas por el índice cuando cambie la regla.
    # Nunca usar la cola como una lista adicional de destinos.
    today=str(descubrir.today())
    stale=[u for u, in c.execute("""SELECT DISTINCT q.source FROM review_queue q
          WHERE q.kind='event' AND q.reason='eligibility_changed' AND q.source LIKE ?
            AND substr(json_extract(q.draft,'$.start'),1,10)>=?
            AND NOT EXISTS (SELECT 1 FROM review_queue newer WHERE newer.source=q.source
                AND newer.reason=q.reason AND json_extract(newer.draft,'$.revision')=?)
          ORDER BY q.source""",(prefix+'%',today,AUDIENCE_REVISION)) if u in links and u not in active]
    targets=list(dict.fromkeys([*active,*due,*sorted(stale,key=priority)[:6]]))
    requests=[dict(adapter='symposium_detail',url=u) for u in targets]
    if 'collect' in src:
        src['collect'].append([dict(r,_channel=src['_channel'],_listing=src['url'],network=src['network']) for r in requests])
    else:each(c,requests,detail,nested=True)


def located(record):
    location=record.get('location')
    if not isinstance(location,dict):return
    label=str(location.get('name') or '')
    if re.fullmatch(r'centro educativo|online|virtual|por confirmar',label.strip(),re.I):return
    # Una dirección puede consignar la provincia como localidad. Solo preferir
    # el municipio explícito del recinto si su provincia coincide con el INE.
    addr=location.get('address')
    if isinstance(addr,dict) and geografia._country(addr.get('addressCountry')) in geografia._COUNTRIES:
        from conectores import PROVINCES, CITY_PROVINCE
        named=re.search(r'(?:[,·] |\bde |\ben )([^(),·]+?)\s+\(([^()]+)\)\s*$',label,re.I)
        if named and (province:=PROVINCES.get(estilos.norm(named[2]))):
            town=geografia.canonical_city(named[1])
            local=addr.get('addressLocality')
            if town:
                if CITY_PROVINCE.get(town)!=province:return
                if geografia.canonical_city(local)!=town and PROVINCES.get(estilos.norm(local or ''))!=province:return
                postal=str(addr.get('postalCode') or '')
                if postal and not postal.startswith(province):return
                return dict(record,location=dict(location,address=dict(addr,addressLocality=town)))
    if geografia.event_place(record)[0]:return record
    # Algunos portales ponen el aula en addressLocality y la dirección completa en name.
    addr=location.get('address')
    if not isinstance(addr,dict) or estilos.norm(str(addr.get('addressCountry',''))) not in ('es','espana','spain'):return
    city,_=geografia.event_place({'location':label})
    if city:
        return dict(record,location=dict(location,address=dict(addr,addressLocality=city)))


def simultaneous_sites(record):
    """Una convocatoria y varias sedes explícitas. El mapa usa la sede de la dirección."""
    location=record.get('location')
    if not isinstance(location,dict):return
    addr=location.get('address')
    if not isinstance(addr,dict):return
    text=str(addr.get('addressLocality') or '')
    if not re.match(r'^simultáneamente en ',text,re.I):return
    if geografia._country(addr.get('addressCountry')) not in geografia._COUNTRIES:return False
    city,_=geografia.event_place({'location':str(location.get('name') or '')})
    parts=re.split(r',\s*|\s+y\s+',text)
    cities=set()
    for part in parts:
        names={geografia.canonical_city(part[m.end():]) for m in re.finditer(r'\b(?:de|en) ',part)}
        names.discard(None)
        if len(names)!=1:return False
        cities.update(names)
    if len(cities)<2 or city not in cities:return False
    return city,text


def detail(c,src,doc):
    from student import change,hold,key,save_event
    url,_,soup=doc
    if url!=src['url']:
        expected=re.sub(r'^/(\d+)/detail/',r'/agenda/show_event/\1/',urlsplit(src['url']).path)
        final=urlsplit(url)
        if (estilos.host(url)==estilos.host(src['url']) and final.path==expected
                and not final.query and not final.fragment):
            return legacy(c,src,doc)
        raise ValueError('Redirección de ficha universitaria')
    rows=[]
    for node in soup.select('script[type="application/ld+json"]'):
        raw=str(node.string or '')
        try:items=list(descubrir.events(json.loads(raw)))
        except ValueError:continue
        rows.extend((item,raw) for item in items if item.get('url')==url)
    if len(rows)!=1:raise ValueError('Falta una ficha Event inequívoca')
    row,raw=rows[0]
    source=(url,raw,'JSON-LD Event')
    state=str(row.get('eventStatus','')).split('/')[-1]
    ident=key('symposium',url)
    existing=c.execute('SELECT status FROM events WHERE id=?',(ident,)).fetchone()
    if estilos.host(url)=='eventos.urjc.es':
        charlas.school_offer(c,url,row)
    if state in ('EventCancelled','EventPostponed'):
        if existing:change(c,None,url,row,state,source)
        return
    if state=='EventRescheduled':row=dict(row,eventStatus='EventScheduled')
    def reject(reason):
        if existing and existing['status']=='active':
            from rastreo import review_status
            review_status(c,url,raw,ident=ident,reason=reason)
        elif not descubrir.iso_day(row.get('endDate')) or descubrir.iso_day(row['endDate'])>=str(descubrir.today()):
            hold(c,'event',url,reason,dict(id=ident,name=row.get('name'),start=row.get('startDate'),revision=AUDIENCE_REVISION))
    if not isinstance(row.get('name'),str) or not isinstance(row.get('description') or '',str):
        return reject('missing_fields')
    title=' '.join(row['name'].split())
    description=row.get('description') or ''
    club=delegation(c,url,description)
    audience=club or audience_match(description)
    if not audience and not description.strip():
        audience=re.search(r'\b(?:congreso|encuentro|jornadas?|congrés|trobada)(?: nacional| internacional)? d(?:e |[’\'])estudiant(?:es|s)\b',row['name'],re.I)
    record=located(row)
    if not audience or EXCLUDE.search(title):return reject('eligibility_changed')
    if re.search(r'\ben todos sus campus\b',description,re.I):return reject('multiple_locations')
    sites=simultaneous_sites(row)
    if sites is False:return reject('multiple_locations')
    if sites:
        record=dict(row,location=dict(address=dict(addressLocality=sites[0],addressCountry='ES')))
    if not record:return reject('location_review')
    # Una dirección administrativa del campus no es la sede de una sesión virtual.
    mode=re.search(r'\bmodalidad\s*:\s*(?:virtual|online|en l[ií]nea)\b',description,re.I)
    virtual=re.search(r'\blugar de impartición\s*:\s*(?:zoom|(?:microsoft )?teams|google meet|webex)\b',description,re.I)
    if mode or virtual:
        if not (mode and virtual) or re.search(r'\b(?:híbrida|presencial|mixta)\b',description,re.I):
            return reject('modality_review')
    elif not str(row.get('eventAttendanceMode','')).endswith('/OfflineEventAttendanceMode'):
        return reject('modality_review')
    item=panorama.session(record,url,dict(kind='symposium',url=url))
    today=descubrir.today()
    if not item or not descubrir.iso_day(row.get('endDate')) or item['start']>str(today+timedelta(days=400)):
        return reject('date_review')
    if not existing and c.execute("""SELECT 1 FROM events WHERE status='active' AND
            (source_url=? OR (name=? AND start=? AND municipality_id=?))""",
            (url,item['name'],item['start'],geografia.municipality_id(item['city']))).fetchone():
        hold(c,'event',url,'possible_duplicate',item)
        return
    if re.search(r'(?:sesión|charla|ponencia) diseñada para que los (?:jóvenes )?estudiantes',description,re.I) and item['start']==item['end']:
        item['type']='Charlas'
    if charlas.AI.search(title) and item['start']==item['end'] and re.search(
            r'\b(?:seminar(?:io)?|charla|conferencia|ponencia)\b',title+' '+description[:200],re.I):
        item['type']='Charlas'
    if re.search(r'actividad formativa|workshop|taller|\bcurso\b',title,re.I):item['type']='Talleres'
    if re.search(r'\bdatath[oó]n\b',title,re.I):item['type']='Hackathons'
    if re.search(r'\b(?:asignatura|curso)\b',description,re.I) and re.search(r'(?:\d\s*ECTS\b|\bECTS\s*:?\s*\d)',description,re.I):
        item['type']='Talleres'
    if re.search(r"\btorneo deportivo\b",title,re.I):item["type"]="Competiciones"
    if sites:
        if mode or item.get('city')!=sites[0]:return reject('multiple_locations')
        item['place']=dict(venue=sites[1],source=url)
    fields={k:(v,raw) for k,v in item.items() if k in ('name','start','end','city','place','registration','organizer','sponsors')}
    from student import json_quote
    if mode:
        country=row['location']['address'].get('addressCountry')
        if not isinstance(country,str) or estilos.norm(country) not in ('es','espana','spain'):
            return reject('location_review')
        for field in ('city','coords','place'):
            item.pop(field,None)
            fields.pop(field,None)
        item.update(city=None,region='España',modality='online')
        fields.update(modality=('online',json_quote(raw,mode[0])),region=('España',raw))
        if not club:fields['eligibility']=('audience',json_quote(raw,audience[0]))
        source=(url,raw,{k:(None if k=='modality' else 'JSON-LD Event') for k in [*fields,'eligibility']})
    if club:
        fields['eligibility']=('organizer',raw)
        save_event(c,ident,item,club[0],source,fields,reschedule=True,remote_correction=bool(mode),
                   extra_proofs=[((url,raw,None),'organizer',club[0],json_quote(raw,club[1]))])
    else:save_event(c,ident,item,None,source,fields,eligibility_doc=(url,raw,json_quote(raw,audience[0])),reschedule=True,remote_correction=bool(mode))

    if c.execute("SELECT 1 FROM events WHERE id=? AND status='active'",(ident,)).fetchone():
        c.execute("DELETE FROM review_queue WHERE kind='event' AND source=? AND reason='eligibility_changed'",(url,))


def legacy(c,src,doc):
    """Plantilla XHTML de Symposium. Nunca deducir el año del mes mostrado en la cabecera."""
    from student import plain,save_event,key,proof,hold
    import programas
    url,text,soup=doc
    ident=key('symposium',src['url'])
    active=c.execute("SELECT id FROM events WHERE id=? AND status='active'",(ident,)).fetchone()
    def review(reason):
        if active:
            if reason in ('eligibility_changed','modality_changed'):
                from rastreo import review_status
                return review_status(c,url,text,ident=ident,reason=reason)
            hold(c,'event',url,reason,dict(id=ident))
    node=soup.select_one('.ag_event')
    if not node:raise ValueError('Falta el contenedor de evento de Symposium')
    def part(cls):
        element=node.select_one('.ag_'+cls)
        return plain(element) if element else ''
    title,venue,body,header=map(part,('title','place','description','date'))
    club=delegation(c,url,body)
    eligibility=club or audience_match(body)
    if programas.STOP.search(body) or programas.STOP.search(title):
        from rastreo import review_status
        return review_status(c,url,text,ident=ident)
    if not (eligibility and 5<len(title)<190 and venue):
        return review('eligibility_changed')
    if EXCLUDE.search(title) or re.search(r'modalidad\s*:\s*(?:virtual|online|en línea)',body,re.I):
        return review('modality_changed')
    label=re.findall(r'\bFecha:\s*(?:[a-zéáí]+,? )?(\d{1,2} de [a-z]+ de 20\d\d)\b',body,re.I)
    if len(label)!=1:return review('date_review')
    day=programas.day(label[0])
    if not day or day<descubrir.today() or day>descubrir.today()+timedelta(days=400):return review('date_review')
    # Los dos extremos deben corresponder al día completo que consta en la descripción.
    dates=re.findall(r'(inicio|fin): [^,]+, (\d{1,2} [a-z]+) (\d\d?:\d\d)',header.lower())
    if ([tag for tag,_,_ in dates]!=['inicio','fin'] or
            any(programas.day(d+' '+str(day.year))!=day for _,d,_ in dates)):
        return review('date_review')
    city,_=geografia.event_place({'location':venue})
    if not city and estilos.host(url)=='eventos.uc3m.es':
        # El campus debe aparecer dos veces, en el campo Campus y en la sede.
        campus=re.fullmatch(r'Campus de la UC3M - (.+)',venue)
        if campus and 'Campus: '+campus[1]+' Aula:' in body:city=geografia.canonical_city(campus[1])
    if not city:return review('location_review')
    if not active and c.execute("""SELECT 1 FROM events WHERE status='active' AND
            (source_url=? OR (name=? AND start=? AND municipality_id=?))""",
            (url,title,str(day),geografia.municipality_id(city))).fetchone():
        return hold(c,'event',url,'possible_duplicate',dict(name=title,city=city,start=str(day)))
    category='Charlas' if title.startswith('Sesión Monográfica') else panorama.category(title)
    item=dict(name=title,url=url,city=city,start=str(day),end=str(day),type=category,place=dict(venue=venue,source=url))
    fields=dict(name=(title,title),start=(str(day),label[0]),end=(str(day),label[0]),city=(city,venue),
                eligibility=('organizer',club[1]) if club else ('audience',eligibility[0]),**{'place.venue':(venue,venue)})
    hours=re.search(r'\bHora: de (\d\d?:\d\d) a (\d\d?:\d\d)',body)
    if hours:
        for i,k in enumerate(('startAt','endAt')):
            h=hours[i+1].zfill(5)
            if h!=dates[i][2].zfill(5) or not re.fullmatch(r'(?:[01]\d|2[0-3]):[0-5]\d',h):
                hold(c,'event',url,'time_disagreement',dict(label=k,header=header,body=hours[0]))
                continue
            if i and ('startAt' not in item or h<=hours[1].zfill(5)):continue
            item[k]=str(day)+'T'+h+':00'
            fields[k]=(item[k],hours[0])
    anchors=[a for a in node.select('.ag_description a[href]') if re.fullmatch(r'Inscripción(?: online)?',plain(a),re.I)]
    if len(anchors)==1 and (target:=descubrir.public_url(anchors[0]['href'],url)):
        item['registration']=dict(source=url,url=target)
        closing=re.search(r'Fecha límite para inscribirse: (\d{1,2} de [a-z]+ de 20\d\d)',body,re.I)
        if closing and (d:=programas.day(closing[1])) and d<=day:
            item['registration']['closes']=str(d)
            fields['registration.closes']=(str(d),closing[0])
    if save_event(c,ident,item,club[0] if club else None,doc,fields,reschedule=True) and item.get('registration'):
        student_supplement(c,'event',ident,(url,str(anchors[0]),'a[href]'),'registration.url',target,str(anchors[0]))


def student_supplement(c,*args):
    from student import supplement
    return supplement(c,*args)
