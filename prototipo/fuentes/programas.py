"""Calendarios de programas estudiantiles. Las fechas proceden de cada convocatoria."""
from datetime import date
import re
from urllib.parse import urljoin,urlsplit,parse_qs

import descubrir,estilos,evidencia,geografia,rastreo

DATE=r'(\d{1,2}) (?:de )?([a-záéíóú]+) (?:de )?(20\d\d)'
STOP=re.compile(r'\b(?:cancelad[ao]s?|aplazad[ao]s?|suspendid[ao]s?|anulad[ao]s?|pospuest[ao]s?|cancel·lad[ae]s?|ajornad[ae]s?|adiad[ao]s?|cancelled|canceled|postponed)\b',re.I)


def status_notice(c,doc):
    """En páginas compartidas solo un aviso vinculado a la sesión permite retirarla."""
    from student import plain,hold
    url,text,soup=doc
    # Una condición sobre el registro no equivale a una cancelación.
    if not STOP.search(text):return False
    if soup:
        for heading in soup.select('h1,h2,h3,[role="alert"]'):
            label=plain(heading)
            match=re.fullmatch(r'(.+?)\s*[-:·–—]\s*('+STOP.pattern+r')[.!]?',label,re.I)
            if match:
                rastreo.review_status(c,url,text,name=match[1])
                return True
    hold(c,'event',url,'status_review',dict(reason='unscoped_notice'))
    return True


def day(stamp):
    match=re.fullmatch(DATE,stamp,re.I)
    if not match:return
    try:return date(int(match[3]),evidencia.MONTHS[match[2].lower()],int(match[1]))
    except (ValueError,KeyError):return


def require(pattern,text):
    match=re.search(pattern,text,re.I)
    if not match:raise ValueError('Ha cambiado el formato del programa estudiantil')
    return match


def audience_event(c,doc,program,edition,title,city,locality,start,end,when,eligibility,
                   *,category='Competiciones',place=None,owner=None,registration=None,slot=None,site=None,ident=None):
    from student import save_event,key,proof,town,supplement
    url,body,_=doc
    if not start or not end or end<start or end<descubrir.local_day(city) or not town(c,city):return
    if not (0<=(end-start).days<=30 and (start-descubrir.today()).days<=550):return
    ident=ident or key('program',program,edition)
    item=dict(name=title,url=url,city=city,type=category,start=str(start),end=str(end))
    fields=dict(name=(title,slot or title),city=(city,locality),start=(str(start),when),end=(str(end),when))
    if place:
        item['place']=dict(place,source=url)
        for k,v in place.items():fields['place.'+k]=(v,v)
    if site:
        source,extra,marker=site
        item.setdefault('place',{}).update(extra,source=source[0])
    if owner:
        item['organizer']=owner
        fields['organizer']=(owner,owner)
    if registration:
        anchor,status=registration
        target=descubrir.public_url(anchor['href'],url)
        if target:
            item['registration']=dict(url=target,source=url)
            if status:item['registration']['status']=status
    if not save_event(c,ident,item,None,doc,fields,eligibility,reschedule=True):return
    if site:
        for k in ('address','postalCode'):
            supplement(c,'event',ident,source,'place.'+k,extra[k],extra[k])
        supplement(c,'event',ident,source,'city',city,city)
        if marker:
            supplement(c,'event',ident,(source[0],marker,'iframe[src] marker'),'place.point',extra['point'],marker)
    if item.get('registration'):
        supplement(c,'event',ident,(url,str(anchor),'a[href]'),'registration',item['registration'],str(anchor))


def first(c,src,doc):
    """Sigue el enlace de la temporada en curso, sin reutilizar las tablas del archivo."""
    from student import document,plain
    url,text,soup=doc
    quote=require(r'estudiantes participan ya en FIRST.{0,12}LEGO.{0,12}League en España',text)[0]
    link=next((a['href'] for a in soup.select('a[href]') if plain(a)=='Eventos Locales'),None)
    target=descubrir.public_url(link or '',url)
    if not target or estilos.host(target)!=estilos.host(url):raise ValueError('Falta el calendario oficial')
    page=document(target)
    if estilos.host(page[0])!=estilos.host(url):raise ValueError('Calendario no verificado')
    first_calendar(c,page,(url,text,quote))


def location(label,address):
    # La cabecera suele nombrar una provincia. Tienen prioridad el CP y el municipio de la sede.
    if re.search(r'\b(?:andorra|portugal|online|on-line|gibraltar)\b',label+' '+address,re.I):return
    postal=re.search(r'\b\d{5}\b',address)
    if postal:
        city,_=geografia.event_place({'location':dict(addressCountry='ES',postalCode=postal[0])})
        if city:return city,address
    for part in reversed(re.split(r',|[–—]',address)):
        name=re.sub(r'\s*\([^()]+\)$','',part.strip())
        city=geografia.canonical_city(name)
        if city:return city,address
    for part in reversed(re.split(r'\s*[–—-]\s*',label)):
        city=geografia.canonical_city(re.sub(r' (?:I{1,3}|Deusto|Challenge|EX y FUTURE EDITION|CH)$','',part,flags=re.I))
        if city:return city,label
    if 'Universidad de la Laguna' in address and 'Aulario César Manrique' in address:
        return geografia.canonical_city('La Laguna'),address


def venue_reference(address,city):
    """El punto ha de ser un marcador oficial de la sede, nunca el centro de un mapa."""
    from student import document
    import math
    if 'Aulario César Manrique' not in address or city!='San Cristóbal de La Laguna':return
    page='https://www.ull.es/servicios/aulario-general-cesar-manrique/informacion/'
    source=document(page)
    if source[0]!=page or 'Aulario General César Manrique' not in source[1]:return
    contact=require(r'(José Luis Moreno Becerra s/n)\..{0,80}Código postal (\d{5})\. San Cristóbal de La Laguna',source[1])
    extra=dict(address=contact[1],postalCode=contact[2])
    frames=source[2].select('iframe[src^="https://www.openstreetmap.org/export/embed.html?"]')
    if len(frames)==1:
        marker=parse_qs(urlsplit(frames[0]['src']).query).get('marker',[])
        if len(marker)==1 and re.fullmatch(r'-?\d+\.\d+,-?\d+\.\d+',marker[0]):
            lat,lon=map(float,marker[0].split(','))
            if math.dist((lon,lat),geografia.coords(city,{}))<.15:
                extra.update(point=[lon,lat],geo=page)
                return source,extra,str(frames[0])
    return source,extra,None


def venue(address):
    if not address or re.search(r'pendiente|por confirmar',address,re.I):return {}
    cp=re.search(r'\b\d{5}\b',address)
    split=re.search(r'\b(?:Carrer|Calle|Ctra\.|Avinguda|Av\.|C/|c/|C\.|Carretera|Avda\.|Kalea|Plaça|La Riera|Avda)\s',address)
    if not split and not cp:return dict(venue=address)
    place={}
    if cp:place['postalCode']=cp[0]
    if split and split.start():place['venue']=address[:split.start()].rstrip(' ,')
    street=address[split.start() if split else 0:cp.start() if cp else None].strip(' ,')
    if street:place['address']=street
    return place


def first_calendar(c,doc,audience):
    from student import plain,hold
    url,text,soup=doc
    season=require(r'20\d\d[/-]\d\d(?=\s*#?[A-Z])',text)[0]
    from student import key
    from listados import reconcile
    seen=set()
    members=set()
    cards=0
    for block in soup.select('.elementor-accordion-item'):
        heading=block.select_one('.elementor-tab-title')
        if not heading or not plain(heading).startswith('FLL '):continue
        cards+=1
        raw=plain(block)
        title=plain(heading)
        label=re.split(r'\s*[–—-]\s*(?=\d|PENDIENTE|'+STOP.pattern+r')',title[4:],flags=re.I)[0].strip()
        # El prefijo territorial no identifica otra sede si el municipio es inequívoco.
        short=re.sub(r'^(?:Región|Provincia|Ciudad) de ','',label,flags=re.I)
        if short!=label and geografia.canonical_city(short):label=short
        ident=key('program','first',(season,label))
        if STOP.search(title):
            members.add(ident)
            if not c.execute("SELECT 1 FROM events WHERE id=? AND status='quarantine'",(ident,)).fetchone():
                rastreo.review_status(c,url,raw,ident=ident)
            continue
        match=re.search(r'DIRECCI[OÓ]N DE CELEBRACI[OÓ]N\s*:\s*(.*?)(?:\s*CONTACTO|$)',raw,re.I)
        address=match[1].strip() if match else ''
        loc=location(label,address)
        if not loc:
            if not re.search('Andorra|Online',title,re.I):
                hold(c,'event',url,'program_city',dict(title=title))
            continue
        city,locality=loc
        dates={plain(row.select('td')[-1]) for row in block.select('tr') if len(row.select('td'))==2 and 'FIRST LEGO League' in plain(row)}
        days={day(re.sub(r' \((?:Mañana|Tarde)\)$','',d,flags=re.I)) for d in dates}
        if STOP.search(raw):
            members.add(ident)
            if re.search(r'(?:evento|torneo|jornada) (?:ha sido )?'+STOP.pattern,raw,re.I):
                rastreo.review_status(c,url,raw,ident=ident)
            else:hold(c,'event',url,'status_review',dict(ids=[ident],name=title))
            continue
        if len(days)!=1 or None in days:
            hold(c,'event',url,'program_date',dict(title=title,dates=sorted(dates)))
            continue
        stamp=days.pop()
        if stamp<descubrir.today():continue
        if stamp.year!=2000+int(season[-2:]):
            hold(c,'event',url,'program_season',dict(title=title,season=season))
            continue
        fingerprint=(city,estilos.norm(address) or label,stamp)
        if fingerprint in seen:continue
        seen.add(fingerprint)
        members.add(ident)
        name='FIRST LEGO League · '+re.sub(r' I{1,3}$','',label)
        try:site=venue_reference(address,city)
        except Exception as exc:
            site=None
            hold(c,'event',url,'venue_lookup',dict(title=title,error=type(exc).__name__))
        audience_event(c,doc,'first',(season,label),name,city,locality,stamp,stamp,sorted(dates)[0],audience,
                       place=venue(address),slot=raw,site=site)
    if not cards:raise ValueError('Faltan las sedes de FIRST LEGO League')
    reconcile(c,url,season,'event',members)


def cansat(c,src,doc):
    url,text,_=doc
    if status_notice(c,doc):return
    audience=require(r'desafía a estudiantes.{0,90}satélite',text)[0]
    match=require(r'(Final Nacional CanSat (20\d{2})) tendrá lugar en (.+?) los días (\d{1,2}) y '+DATE,text)
    city=geografia.canonical_city(match[3])
    start=day(f'{match[4]} {match[6]} {match[7]}')
    end=day(f'{match[5]} {match[6]} {match[7]}')
    if city and match[2]==match[7]:
        audience_event(c,doc,'cansat',match[2],match[1],city,match[3],start,end,match[0],(url,text,audience))


def uc3m(c,src,doc):
    """Se admite un taller si su propia ficha acredita la fecha común y el tema tecnológico."""
    from student import plain
    url,text,soup=doc
    link=next((a['href'] for a in soup.select('a[href]') if 'stem4girls' in estilos.norm(plain(a))),None)
    if not link:raise ValueError('Sin programación de STEM4Girls')
    from student import document
    page=urljoin(url,link)
    if estilos.host(page)!=estilos.host(url):raise ValueError('Enlace externo')
    url,text,soup=document(page)
    if estilos.host(url)!=estilos.host(page):raise ValueError('Programa sin verificar')
    audience=require(r'talleres científicos y tecnológicos a niñas y jóvenes.{0,65}ESO',text)[0]
    common=require(r'Todos los talleres se impartirán en el (campus de ([\wÁ-ú]+)) el \w+ ('+DATE+r')',text)
    stamp=day(common[3])
    city=geografia.canonical_city(common[2])
    for h in soup.select('h2'):
        heading=plain(h)
        title=heading.split(' (AFORO')[0]
        if not re.search('robótica|tecnológic|programación|telecomunicaciones|informática|CryptoQuest|electrónica|inteligencia artificial',title,re.I):continue
        block=h.find_parent(lambda n:n.name=='div' and re.search('Fechas?:',plain(n)))
        if not block:continue
        body=plain(block)
        if STOP.search(body):
            from student import key
            rastreo.review_status(c,url,body,ident=key('program','stem4girls',(common[6],title)))
            continue
        if re.findall(r'Fechas?: (.+?)(?:\.|$)',body)!=[common[3]]:continue
        anchor=next((a for a in block.select('a[href]') if plain(a)=='Inscripción'),None)
        registration=(anchor,'soldout' if 'AFORO COMPLETO' in heading else None) if anchor else None
        audience_event(c,(url,text,soup),'stem4girls',(common[6],title),title,city,common[2],stamp,stamp,
                       common[0],(url,text,audience),category='Talleres',place={'venue':common[1]},
                       owner='Universidad Carlos III de Madrid',registration=registration,slot=body)


def regional_sites(c,src,doc):
    """Solo una página de localización oficial puede resolver una sede sin municipio."""
    from student import document,plain,key,save_event,proof,town,supplement
    url,text,soup=doc
    domain=estilos.host(url).removeprefix('www.')
    if domain not in {'olimpiadainformatica.uib.es','oig.gal'}:return False
    if STOP.search(text):
        rastreo.review_status(c,url,text,name=src['name'])
        return True
    if src['name'] not in text:return False
    places=[]
    if domain=='olimpiadainformatica.uib.es':
        dates=require(r'se celebrará el día ('+DATE+r')',text)
        if 'en el campus de Mallorca y las sedes de Eivissa-Formentera y Menorca' not in text:return False
        path=soup.find('a',href=re.compile('/localizacion/$'))
        if not path:return False
        target=urljoin(url,path['href'])
        if estilos.host(target)!=estilos.host(url):return False
        address_doc=document(target)
        if estilos.host(address_doc[0])!=estilos.host(url):return False
        pattern=r'(?:Campus de Mallorca|Seu d’Eivissa i Formentera|Seu de Menorca): (.+?) – (.+?)\. (\d{5}) (\w+)\.'
        for place in re.finditer(pattern,address_doc[1]):
            venue,street,cp,city=place.groups()
            resolved=geografia.canonical_city(city)
            if cp.startswith('07') and str(town(c,city)).startswith('07'):
                places.append((resolved,city,dict(venue=venue,address=street,postalCode=cp)))
    else:
        dates=require(r'Se desarrollará de manera presencial el \w+ ('+DATE+
                      r') por la tarde en la (Escuela Superior de Ingeniería Informática de la Universidad de Vigo)',text)
        address_doc=document('https://esei.uvigo.es/')
        if estilos.host(address_doc[0])!='esei.uvigo.es' or 'Escola Superior de Enxeñaría Informática' not in address_doc[1]:return False
        place=require(r'ESEI Campus de (\w+) - Edif\. Politécnico (\d{5}) - \1',address_doc[1])
        places.append((place[1],place[1],dict(venue=dates[5],postalCode=place[2])))
    stamp=day(dates[1])
    if not stamp or stamp<descubrir.today() or not places:return False
    signup=next((a for a in soup.select('a[href]') if re.fullmatch(r'Inscripción|Pre-inscríbete aquí',plain(a),re.I)),None)
    for city,locality,place in places:
        title=src['name']
        ident=key('regional',title,city,stamp.year)
        row=dict(name=title,url=url,type='Competiciones',start=str(stamp),end=str(stamp),city=city,
                 place=dict(place,source=address_doc[0]),listingUrl=src['index'])
        target=descubrir.public_url(signup['href'],url) if signup else None
        if target:row['registration']=dict(source=url,url=target)
        fields=dict(name=(title,title),start=(str(stamp),dates[0]),end=(str(stamp),dates[0]))
        if not save_event(c,ident,row,None,doc,fields,eligibility_doc=src['audience'],reschedule=True):continue
        supplement(c,'event',ident,address_doc,'city',city,locality)
        for k,v in place.items():
            supplement(c,'event',ident,address_doc if v in address_doc[1] else doc,'place.'+k,v,v)
        if target:supplement(c,'event',ident,(url,str(signup),'a[href]'),'registration',target,str(signup))
    return True


def aula_emprende(c,src,doc):
    """Cruza cada palmarés con las bases del mismo curso. No se publican datos personales."""
    from student import document,hold
    base,text,soup=doc
    year=descubrir.today().year
    paths=set()
    for a in soup.select('a[href]'):
        url=descubrir.public_url(a['href'],base)
        if not url or estilos.host(url)!=estilos.host(base):continue
        match=re.search(r'/curso-(20\d\d)-(20\d\d)/premios-ideas-aula-emprende-.*presentaciones-y-entrega-de-premios\.html$',url)
        if match and year-2<=int(match[2])<=year and int(match[2])==int(match[1])+1:paths.add(url)
    if not paths:raise ValueError('Faltan resultados recientes de Aula Emprende')
    from student import each
    def edition(c,source,page):
        target=source['url']
        if page[0]!=target:raise ValueError('Cambio de edición de Aula Emprende')
        prefix=target.rsplit('/',1)[0]+'/'
        links={urljoin(target,a['href']) for a in page[2].select('a[href]')}
        rules=[link for link in links if link.startswith(prefix+'programa-ideas-aula-emprende-') and link.endswith('-estudiantes.html')]
        if len(rules)!=1:
            return hold(c,'startup',target,'missing_rules',dict(program='Ideas Aula Emprende'))
        terms=document(rules[0])
        if terms[0]!=rules[0]:raise ValueError('Cambio de bases de Aula Emprende')
        award_projects(c,page,terms)
    each(c,[dict(url=target,adapter='aula_edition') for target in sorted(paths,reverse=True)[:3]],edition,nested=True)


def award_projects(c,page,terms):
    from student import key,proof,verify,university,hold
    url,text,_=page
    eligibility=require(r'desarrollar una idea.{0,80}equipo, que estará formado por [\d, o]+ estudiantes matriculados en cualquier grado o estudio propio de la UA',terms[1])[0]
    published=require(r'Alicante\. \w+, ('+DATE+r')',text)[1]
    stamp=day(published)
    if not stamp or stamp>descubrir.today() or stamp.year!=int(url.split('/curso-')[1][5:9]):
        raise ValueError('Fecha de premios dudosa')
    historical=c.execute("SELECT date(?)<date(?,'-24 months')",(str(stamp),str(descubrir.today()))).fetchone()[0]
    recent={r[0] for r in c.execute("SELECT id FROM startups WHERE status='active' AND date(last_confirmed_at)>=date(?,'-24 months')",(str(descubrir.today()),))}
    if historical and not recent:return
    program=require(r'Ideas Aula Emprende 20\d\d-20\d\d',text)[0]
    if program.split()[-1]!=url.split('/curso-')[1].split('/')[0]:raise ValueError('Curso distinto')
    quote=require(r'PROYECTOS GANADORES (.{1,420}?) NOTA DE PRENSA',text)[0]
    prizes=re.findall(r'\b(\d)º Premio (.+?)(?= \dº Premio| NOTA DE PRENSA)',quote)
    if not prizes or len(prizes)!=quote.count('º Premio'):raise ValueError('Listado incompleto de proyectos')
    for _,name in prizes:
        if len(name)>85 or not name.isupper():
            hold(c,'startup',url,'name_review',dict(name=name[:85]))
            continue
        identity=university(c,'Universidad de Alicante')
        same=[r for r in c.execute('SELECT * FROM startups WHERE university_id=?',(identity,))
              if estilos.norm(r['name'])==estilos.norm(name)]
        if len(same)>1 or same and same[0]['program_or_hackathon']!=program:
            hold(c,'startup',url,'program_change',dict(name=name,program=program))
            continue
        if historical and not (same and same[0]['id'] in recent):continue
        # Mantener las rutas públicas históricas también en una reconstrucción sin BD.
        ident=same[0]['id'] if same else key('startup',estilos.norm(name),url)
        c.execute("""INSERT OR IGNORE INTO startups
            (id,name,university_id,program_or_hackathon,founder_basis,stage,source_url,reconfirm_due_at)
            VALUES(?,?,?,?,'student','proyecto',?,datetime('now','+6 months'))""",
            (ident,name,university(c,'Universidad de Alicante'),program,url))
        from student import reviewed
        if reviewed(c,'startup',ident):continue
        row=c.execute('SELECT name,status FROM startups WHERE id=?',(ident,)).fetchone()
        if row['status'] in ('archived','quarantine'):continue
        if row['name']!=name:
            hold(c,'startup',url,'name_change',dict(id=ident,name=name))
            continue
        basis=proof(c,'startup',ident,terms,'eligibility','student',eligibility)
        verify(c,'startup',ident,page,dict(name=(name,name),stage=('proyecto',quote),
               program=(program,program),datePublished=(str(stamp),published)),[basis])


SOURCES={'first':first,'cansat':cansat,'stem4girls':uc3m,'aula_emprende':aula_emprende}


def cyberlehia(c,src,doc):
    """La fase en línea y el plazo de alta no son la fecha de la final presencial."""
    from student import save_event,key,proof,plain,supplement
    url,text,soup=doc
    if url!=src['url']:raise ValueError('Cambio de bases de la competición')
    year=require(r'CyberLehia (20\d\d) Fases de la competición',text)
    audience=require(r'Puede participar cualquier alumna o alumno de Centros Integrados de Formación Profesional de Euskadi',text)[0]
    final=require(r'Final: El (\d{1,2} de [a-z]+)\. Sede de la final: ([A-Za-záéíóúñ /-]+?)\s*\.',text)
    city=geografia.canonical_city(final[2])
    stamp=day(final[1]+' de '+year[1])
    if status_notice(c,doc):return
    if not city or not stamp or stamp<descubrir.today():return
    ident=key('cyberlehia','final',year[1])
    item=dict(name='CyberLehia '+year[1]+' · Final',url=url,type='Competiciones',city=city,start=str(stamp),end=str(stamp))
    fields=dict(eligibility=('audience',audience),name=(item['name'],year[0]),city=(city,final[2]),
                start=(str(stamp),final[0]),end=(str(stamp),final[0]),year=(year[1],year[0]))
    window=re.search('La inscripción estará abierta del ('+DATE+') al ('+DATE+')',text,re.I)
    anchors=[a for a in soup.select('a[href]') if plain(a).startswith('Inscríbete')]
    anchor=anchors[0] if len(anchors)==1 else None
    target=descubrir.public_url(anchor['href'],url) if anchor else None
    if window and target:
        opening,closing=day(window[1]),day(window[5])
        if opening and closing and opening<=closing<stamp:
            item['registration']=dict(source=url,url=target,opens=str(opening),closes=str(closing))
            for field in ('opens','closes'):fields['registration.'+field]=(item['registration'][field],window[0])
    def publish(code,record,evidence):
        if save_event(c,code,record,None,doc,evidence,reschedule=True) and record.get('registration'):
            supplement(c,'event',code,(url,str(anchor),'a[href]'),'registration.url',target,str(anchor))
    publish(ident,item,fields)
    phase=re.search(r'Primera fase \(Online CTF\): Del (\d{1,2}) al (\d{1,2}) de ([a-z]+)\.',text,re.I)
    if not phase:return
    first,last=[day(n+' de '+phase[3]+' de '+year[1]) for n in phase.group(1,2)]
    if not first or not last or not (first<=last<stamp and descubrir.today()<=last):return
    title='CyberLehia '+year[1]+' · CTF en línea'
    remote=dict(name=title,url=url,type='CTF',city=None,region='País Vasco',modality='online',
                start=str(first),end=str(last))
    remote_fields=dict(eligibility=('audience',audience),name=(title,year[0]),year=(year[1],year[0]),
                       modality=('online',phase[0]),region=('País Vasco',audience),
                       start=(str(first),phase[0]),end=(str(last),phase[0]))
    if item.get('registration') and opening<=last:
        remote['registration']=dict(item['registration'])
        for attr in ('opens','closes'):remote_fields['registration.'+attr]=fields['registration.'+attr]
    publish(key('cyberlehia','ctf',year[1]),remote,remote_fields)


def ciberseg(c,src,doc):
    """Jornadas y talleres de la Escuela Politécnica. Verificar el municipio en la propia escuela."""
    from student import plain,save_event,key,proof,document
    from bs4 import BeautifulSoup
    url,text,soup=doc
    if url!=src['url']:raise ValueError('Cambio de sede electrónica')
    audience=re.search(r'(?i)(?:organiza(?:n|das? por)?|coorganiza(?:n|das? por)?)\s*:?\s*(?:las )?Delegaciones de Estudiantes de la Escuela Politécnica Superior',text)
    venue=require(r'Salón de Actos de la Escuela Politécnica Superior de la Universidad de Alcalá',text)[0]
    title=next(plain(h) for h in soup.select('h3') if 'JORNADAS DE SEGURIDAD Y CIBERDEFENSA' in plain(h))
    when=require(r'\b(\d{1,2}) y ('+DATE+')',text)
    first,last=day(when[1]+when[2][len(when[3]):]),day(when[2])
    if STOP.search(text):
        from student import hold
        return rastreo.review_status(c,url,text,name=title)
    if not first or not last or last<descubrir.today() or not 0<=(last-first).days<=5:return
    address,site=estilos.fetch(src['location'],max_delay=60)
    if site!=src['location']:raise ValueError('Cambio de escuela')
    location=plain(BeautifulSoup(address,'html.parser'))
    require(r'Escuela Politécnica Superior',location)
    city=require(r'\b28805 (Alcalá de Henares) \(Madrid\)',location)[1]
    def save(page,label,category,room,a,b,dates,eligibility,hour=None,org=None):
        target,body,_=page
        ident=key('ciberseg',a.year,estilos.norm(label))
        item=dict(name=label,url=target,type=category,city=city,start=str(a),end=str(b),place=dict(venue=room,source=target))
        fields=dict(name=(label,label),start=(str(a),dates),end=(str(b),dates),eligibility=('audience',eligibility),
                    **{'place.venue':(room,room)})
        if hour:
            item['startAt']=str(a)+'T'+hour.zfill(5)+':00'
            fields['startAt']=(item['startAt'],hour)
        if org:fields['eligibility']=('organizer',eligibility)
        save_event(c,ident,item,org,page,fields,reschedule=True,
                   extra_proofs=[((site,location,None),'city',city,city)])
    if audience:
        from student import organization,supplement
        name=audience[0][audience[0].lower().index('delegaciones de estudiantes'):]
        group=organization(c,doc,name,'Delegaciones estudiantiles',audience[0],'Universidad de Alcalá',city)
        supplement(c,'organization',group,(site,location,None),'city',city,city)
        supplement(c,'organization',group,doc,'university','Universidad de Alcalá','Universidad de Alcalá')
        save(doc,title,'Conferencias',venue,first,last,when[0],audience[0],org=group)
    else:
        # La prioridad del alumnado en los talleres no acredita las charlas del congreso.
        from student import hold
        ident=key('ciberseg',first.year,estilos.norm(title))
        c.execute("DELETE FROM activity WHERE event_id=?",(ident,))
        c.execute("""UPDATE events SET status='quarantine',status_reason='missing_eligibility'
                     WHERE id=? AND status='active' AND source_url=?""",(ident,url))
        hold(c,'event',url,'missing_eligibility',dict(name=title))
    link=next((a for a in soup.select('a[href]') if plain(a)=='Talleres'),None)
    if link is None:return
    target=descubrir.public_url(link['href'],url)
    if target!=urljoin(url,'/talleres'):return
    def workshops(c,sub,page):
        final,body,section=page
        if final!=target:return
        if STOP.search(body):return rastreo.review_status(c,final,body)
        # El público se acredita en la introducción de los talleres. Un descuento o
        # preferencia de aforo no identifica a sus destinatarios.
        from symposium import audience_match
        from datetime import timedelta
        from student import hold
        first_group=section.find('h3')
        intro=body.split(plain(first_group),1)[0] if first_group else ''
        policy=audience_match(intro)
        if not policy:
            for row in c.execute("SELECT id FROM events WHERE status='active' AND source_url=? AND start BETWEEN ? AND ?",
                                 (final,str(first-timedelta(days=21)),str(last))).fetchall():
                c.execute("UPDATE events SET status='quarantine',status_reason='missing_eligibility' WHERE id=?",(row[0],))
                hold(c,'event',final,'missing_eligibility',dict(id=row[0]))
            return hold(c,'event',final,'missing_eligibility',dict(name='Talleres'))
        signal=policy[0]
        for heading in section.select('h4'):
            date_heading=heading.find_previous('h3')
            span=heading.find_previous_sibling()
            if not date_heading or not span or span.name!='span':continue
            label=plain(heading)
            match=re.search(DATE,plain(date_heading),re.I)
            slot=re.fullmatch(r'([01]?\d:[0-5]\d|2[0-3]:[0-5]\d) · (.+)',plain(span))
            stamp=day(match[0]) if match else None
            if (not slot or not stamp or not label.startswith('Workshop ') or
                    stamp<descubrir.today() or not 0<=(last-stamp).days<=21):continue
            save(page,label,'Talleres',slot[2],stamp,stamp,match[0],signal,slot[1])
    from student import each
    each(c,[dict(url=target,adapter='workshops')],workshops,nested=True)


SOURCES.update(cyberlehia=cyberlehia,ciberseg=ciberseg)


def ioai(c,src,doc):
    """El enlace «El ciclo» distingue la convocatoria española del archivo y la final mundial."""
    from student import document,plain
    url,_,soup=doc
    links={urljoin(url,a['href']) for a in soup.select('a[href]') if plain(a).startswith('El ciclo ')}
    if len(links)!=1 or url!=src['url']:raise ValueError('Ciclo IOAI ambiguo')
    target=links.pop()
    stamp=re.fullmatch(r'https://ioai-spain\.org/es/competitions/ioai-(20\d\d)-(20\d\d)/',target)
    if not stamp or int(stamp[2])!=int(stamp[1])+1:raise ValueError('Edición IOAI desconocida')
    page=document(target)
    if page[0]!=target:raise ValueError('Cambio de edición IOAI')
    ioai_sessions(c,page,*stamp.groups())


def ioai_sessions(c,doc,first_year,last_year):
    from student import save_event,key,hold,plain,supplement
    url,text,soup=doc
    edition='IOAI España '+first_year+'–'+last_year
    hero=soup.select_one('#hero')
    if not hero or edition not in plain(hero):raise ValueError('Edición IOAI sin confirmar')
    audience=require(r'estudiantes de secundaria entrenan y prueban modelos reales de IA',text)[0]
    if status_notice(c,doc):return
    months='ene feb mar abr may jun jul ago sept oct nov dic'.split()
    seats=re.search(r'La final nacional y el campamento de selección son presenciales, en ([^.,?;]+)\.',text)
    calendar=' '.join(plain(node) for node in soup.select('summary.cycle-phases_row'))
    if not calendar:raise ValueError('Calendario IOAI ausente')
    for title in ('Fase 1','Fase 2','Final nacional','Campamento de selección'):
        match=list(re.finditer(r'\b'+re.escape(title)+r' (\d{1,2}) [–-] (\d{1,2}) ([a-z]+) (20\d\d)\b',text))
        if not match:continue
        if len(match)!=1 or match[0][3] not in months:
            hold(c,'event',url,'ambiguous_dates',dict(phase=title))
            continue
        slot=match[0]
        if title!='Campamento de selección' and slot[0] not in calendar:continue
        if slot[4] not in (first_year,last_year):continue
        start,end=[date(int(slot[4]),months.index(slot[3])+1,int(n)) for n in slot.group(1,2)]
        if end<descubrir.today() or end<start:continue
        name=edition+' · '+title
        ident=key('ioai',edition,title)
        item=dict(name=name,type='Competiciones',url=url,start=str(start),end=str(end))
        fields=dict(name=(name,slot[0]),edition=(edition,edition),eligibility=('audience',audience),
                    start=(str(start),slot[0]),end=(str(end),slot[0]))
        if title.startswith('Fase'):
            online=re.match(r' La fase '+title[-1]+r' (?:también )?se celebra en línea\b',text[slot.end():])
            conflict=re.search(r'la fase regional puede realizarse en un centro autonómico u online',text,re.I)
            if not online or (title=='Fase 2' and conflict):
                hold(c,'event',url,'modality_review',dict(phase=slot[0],quote=conflict[0] if conflict else None))
                continue
            item.update(city=None,region='España',modality='online')
            fields.update(modality=('online',online[0]),region=('España',edition))
        else:
            city=geografia.canonical_city(seats[1]) if seats else None
            if not city:
                hold(c,'event',url,'venue_review',dict(phase=slot[0]))
                continue
            item['city']=city
            fields['city']=(city,seats[0])
            if title=='Campamento de selección':
                if not text.startswith(' Los estudiantes invitados',slot.end()):continue
                fields['eligibility']=('audience',slot[0]+' Los estudiantes invitados')
        # La inscripción inicial no es una convocatoria abierta para las fases por invitación.
        if title=='Fase 1':
            anchor=next((a for a in hero.select('a[href]') if plain(a)=='Inscribirse'),None)
            if anchor and urljoin(url,anchor['href'])=='https://ioai-spain.org/es/sign-up/':
                item['registration']=dict(url=urljoin(url,anchor['href']),source=url)
        if save_event(c,ident,item,None,doc,fields,reschedule=True) and item.get('registration'):
            supplement(c,'event',ident,(url,str(anchor),'a[href]'),'registration.url',item['registration']['url'],str(anchor))


SOURCES['ioai']=ioai


def aptt(c,src,doc):
    """El índice de la asociación mezcla convocatorias y resultados de distintos cursos."""
    from student import plain,each
    from urllib.parse import quote
    url,_,soup=doc
    if url.rstrip('/')!=src['url'].rstrip('/'):raise ValueError('Cambio del portal APTT')
    candidates={}
    for link in soup.select('a[href]'):
        launch=re.fullmatch(r'Lanzamiento de la ([IVXL]+) Olimpiada de (?:la )?Tecnología.*?Curso:\s*(20\d\d)/(\d\d)',plain(link),re.I)
        if not launch:continue
        year=int(launch[2])+1
        if year%100!=int(launch[3]) or year not in (descubrir.today().year,descubrir.today().year+1):continue
        target=urlsplit(urljoin(url,link['href']))
        if (target.scheme,target.netloc)!=('https','aptecnotoledo.wixsite.com') or not target.path.startswith('/aptt/single-post/'):continue
        path=quote(target.path,safe='/%-')
        href=target._replace(path=path,query='',fragment='').geturl()
        candidates[href]=dict(adapter='aptt_detail',url=href,course=launch[0],number=launch[1],year=year)
    if not candidates:raise ValueError('Sin convocatoria APTT vigente')
    each(c,list(candidates.values()),aptt_final,nested=True)


def aptt_final(c,src,doc):
    from student import save_event,key,hold
    url,text,_=doc
    if url!=src['url'] or src['course'] not in text:raise ValueError('Curso distinto en la ficha de Toledo')
    title=src['number']+' Olimpiada de Tecnología de Toledo'
    audience=require(re.escape(title)+r', una iniciativa dirigida al alumnado de [^,]{1,62}Bachillerato',text)[0]
    ident=key('aptt',src['year'],src['number'])
    if STOP.search(text):return rastreo.review_status(c,url,text,ident=ident)
    markers=list(re.finditer(r'final presencial en las instalaciones de la (EIIA de Toledo), (prevista para el|que se celebrará el) ('+DATE+r')',text))
    when=day(markers[0][3]) if len(markers)==1 else None
    if not when or when.year!=src['year']:
        return hold(c,'event',url,'date_review',dict(name=title))
    if when<descubrir.today():return
    stamp=markers[0]
    item=dict(name=title+' · Final',url=url,city='Toledo',type='Competiciones',place=dict(venue=stamp[1],source=url))
    fields={'eligibility':('audience',audience),'city':('Toledo',stamp[0]),'name':(item['name'],title),
            'place.venue':(stamp[1],stamp[0])}
    if stamp[2].startswith('prevista'):
        item.update(expected='Fecha prevista · '+stamp[3],expectedStart=str(when))
        fields['expected']=(item['expected'],stamp[0])
        fields['expectedStart']=(str(when),stamp[0])
    else:
        item.update(start=str(when),end=str(when))
        fields['start']=fields['end']=(str(when),stamp[0])
    save_event(c,ident,item,None,doc,fields,reschedule=True)


SOURCES['aptt']=aptt
