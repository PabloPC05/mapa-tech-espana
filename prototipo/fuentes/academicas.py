"""Convocatorias multidisciplinares y resultados de programas universitarios."""
from datetime import date
import re
from urllib.parse import urljoin
import descubrir,estilos,geografia,programas


def session(c,doc,title,city,where,when,stamp,students,category,end=None):
    if not stamp or (end or stamp)<descubrir.today():return
    programas.audience_event(c,doc,'academic',(doc[0],stamp.year),title,city,where,stamp,end or stamp,
                             when,(doc[0],doc[1],students),category=category)


def conference(c,src,doc):
    from student import plain,hold
    url,text,page=doc
    if programas.status_notice(c,doc):return
    if 'FORUN Campus Universitario Pamplona' in text:
        m=re.search(r'(Un congreso de estudiantes para estudiantes) [^.]{1,125}? ('+programas.DATE+r') Ed\. de Ciencias',text,re.I)
        if m and 'FORUN '+m[5] in text:
            return session(c,doc,'FORUN '+m[5],'Pamplona','FORUN Campus Universitario Pamplona',m[2],programas.day(m[2]),m[1],'Conferencias')
    else:
        title=plain(page.h1) if page.h1 else ''
        m=re.search(r'se celebrará (del (\d{1,2}) al ('+programas.DATE+r')), en el campus de (València)',text,re.I)
        students=re.search(r'organizado por \d+ estudiantes de la Universitat Politècnica de València',text,re.I)
        if m and students and title.startswith('Congreso ') and m[6] in title:
            last=programas.day(m[3])
            if last:
                return session(c,doc,title,'Valencia',m[7],m[1],last.replace(day=int(m[2])),students[0],'Conferencias',last)
    hold(c,'event',url,'conference_review',{})


def philosophy(c,src,doc):
    from student import hold
    url,text,page=doc
    if programas.status_notice(c,doc):return
    match=re.search(r'(20\d\d) ([IVX]+ OLIMPIADA DE FILOSOFÍA) Celebración de la Olimpiada\s*:\s*Fecha: ('+
                    programas.DATE+r') Hora: .{1,25}?Lugar: Aulario II Requisitos\s*:\s*(Alumnado .{1,95}?Bachillerato)',text,re.I)
    where='San Vicente del Raspeig'
    if not match or match[1]!=match[6] or where not in text:return hold(c,'event',url,'olympiad_review',{})
    return session(c,doc,match[2],geografia.canonical_city(where),where,match[3],programas.day(match[3]),match[7],'Competiciones')


def olympiads(c,src,doc):
    from student import each
    url,text,page=doc
    if 'Olimpiadas del Conocimiento' not in text:raise ValueError('Directorio de olimpiadas sin verificar')
    links=set()
    for a in page.select('a[href]'):
        target=urljoin(url,a['href'])
        m=re.fullmatch(re.escape(url.rstrip('/'))+r'/olimpiada-[a-z-]+-(20\d\d)/?',target)
        if m and int(m[1]) in (descubrir.today().year,descubrir.today().year+1):links.add(target)
    if not links:raise ValueError('Sin olimpiadas en curso')
    each(c,[dict(adapter='fase_local',url=x) for x in sorted(links)],local,nested=True)


def local(c,src,doc):
    from student import hold,plain
    url,text,page=doc
    if url!=src['url'] or not page.h1:raise ValueError('Ha cambiado la ficha')
    title=plain(page.h1)
    if programas.status_notice(c,doc):return
    year=re.fullmatch(r'Olimpiada .+ (20\d\d)',title)
    audience=re.search(r'¿Quién puede participar\?.{0,770}?Bachillerato',text,re.I)
    clause=re.search(r'(?:Fecha y lugar de (?:realización de )?la (?:Fase Local|prueba)|La prueba se llevará a cabo el día) (.{1,460}?)(?:Fecha y lugar de la Fase Nacional|Fase Nacional|$)',text,re.I)
    if not clause:
        clause=re.search(r'(?:Fecha y lugar de (?:realización de )?la (?:Fase Local|prueba)|La prueba se llevará a cabo el día) (.{1,320})',text,re.I)
    block=clause[1] if clause else ''
    match=re.search(r'\b(\d{1,2} de [a-z]+)(?: de (20\d\d))?\b',block,re.I)
    if not (year and audience and match and (not match[2] or match[2]==year[1])
            and 'Facultad' in block and 'Universidad de Sevilla' in text and 'inscripci' not in block[:match.start()].lower()
            and 'pendiente' not in block.lower()):
        return hold(c,'event',url,'olympiad_review',dict(title=title))
    stamp=programas.day(match[1]+' de '+year[1])
    if not stamp or stamp<descubrir.today():return
    return session(c,doc,title,'Sevilla','Universidad de Sevilla',clause[0],stamp,audience[0],'Competiciones')


def awards(c,src,doc):
    from student import hold,startup
    url,text,page=doc
    published=re.search(r'\b\d\d \| \d\d \| 20\d\d\b',text)
    program='The Investinn Hour'
    university='Universidad de Navarra'
    if not published or university not in text or program not in text or 'proyectos premiados' not in text:
        raise ValueError('Programa sin acreditar')
    for m in re.finditer(r'(?:fue para|recayó en) ([\w -]{2,52}), (?:impulsad[oa]|desarrollad[oa]) por [^.]{1,300}?(?:estudiante de [^,.]{2,100}|alumnis? del [^,.]{2,100})',text):
        quote=m[0]
        if 'estudiante de ' not in quote:
            hold(c,'startup',url,'founder_review',dict(name=m[1],quote=quote))
            continue
        startup(c,dict(adapter='project',name=m[1],university=university,program=program,
                       quote=quote,stage='proyecto',stageQuote='proyectos premiados',published=published[0]),doc)


def dreambig(c,src,doc):
    from student import each
    url,text,page=doc
    if estilos.host(url)!='www.ucm.es':raise ValueError('Índice ajeno al programa')
    urls=set()
    for a in page.select('a[href]'):
        target=urljoin(url,a['href'])
        m=re.fullmatch(r'https://www\.ucm\.es/compluemprende/dream-?big-ucm(?:-[a-z]+)*-(20\d\d)/?',target)
        if m and descubrir.today().year-1<=int(m[1])<=descubrir.today().year:urls.add(target)
    if not urls:raise ValueError('Sin ediciones recientes de DreamBig')
    each(c,[dict(adapter='dreambig_result',url=u) for u in sorted(urls)],dream_result,nested=True)


def dream_result(c,src,doc):
    from student import startup,hold,supplement
    url,text,page=doc
    if src['url']!=url:raise ValueError('Edición sin confirmar')
    year=url.rstrip('/')[-4:]
    program=re.search(r'Dream ?Big UCM '+year+r'\b',text,re.I)
    winners=list(re.finditer(r'\bestudiantes del máster universitario [^.;]{1,140}?resultaron ganador[ae]s con su propuesta ([\w -]{2,52}),',text))
    if (not program or len(winners)!=1 or 'proyectos finalistas' not in text
        or 'Universidad Complutense' not in text or int(year) not in (descubrir.today().year,descubrir.today().year-1)):
        return hold(c,'startup',url,'award_review',dict(edition=year))
    winner=winners[0]
    ident=startup(c,dict(adapter='student_award',name=winner[1].strip(),program=program[0],
                   university='Universidad Complutense de Madrid',quote=winner[0],
                   stage='proyecto',stageQuote='proyectos finalistas'),doc)
    if ident:supplement(c,'startup',ident,doc,'edition',year,program[0])


def faculty_fairs(c,src,doc):
    """Solo una coincidencia de nombre y subdominio de club identifica la feria."""
    from student import plain,hold,key,save_event
    url,text,page=doc
    if url!=src['url'] or estilos.host(url)!='www.upm.es' or 'Eventos de Empleo' not in text:
        raise ValueError('Agenda de centros no reconocida')
    groups=c.execute("""SELECT DISTINCT o.id,o.name,ch.url,m.name FROM organizations o
          JOIN organization_channels ch ON o.id=ch.organization_id JOIN municipalities m ON o.municipality_id=m.id
          JOIN universities u ON u.id=o.university_id WHERE u.name='Universidad Politécnica de Madrid'
          AND o.status='active' AND ch.enabled AND ch.verified_at IS NOT NULL AND ch.kind='website'""").fetchall()
    for a in page.select('p > a[href]'):
        title=plain(a)
        label=re.fullmatch(r'(.+?) (20\d\d)',title)
        if not label:continue
        line=plain(a.parent)
        if not line.startswith(('ETS ','Escuela ')):continue
        match=re.search(re.escape(title)+r' - del (\d{1,2}) al ('+programas.DATE+r')$',line)
        target=descubrir.public_url(a['href'],url)
        if not match or label[2]!=match[5] or not target:continue
        domain=estilos.host(target)
        owners={(oid,city) for oid,name,link,city in groups if estilos.norm(name)==estilos.norm(label[1])
                and (base:=estilos.host(link)).endswith('.upm.es') and base.count('.')>=3
                and (domain==base or domain.endswith('.'+base))}
        last=programas.day(match[2])
        first=programas.day(re.sub(r'^\d+',match[1],match[2]))
        if not first or not last or not 0<=(last-first).days<=7 or last<descubrir.today():continue
        if len(owners)!=1 or next(iter(owners))[1] not in text:
            hold(c,'event',url,'fair_review',dict(title=title))
            continue
        oid,city=owners.pop()
        item=dict(name=title,url=url,city=city,type='Conferencias',start=str(first),end=str(last))
        fields=dict(name=(title,title),start=(str(first),line),end=(str(last),line),city=(city,city),
                    eligibility=('organizer',line))
        save_event(c,key('faculty_fair',oid,label[2]),item,oid,doc,fields,reschedule=True,
                   extra_proofs=[((url,str(a),'a[href]'),'organizer',oid,a['href'])])


SOURCES={'ferias_upm':faculty_fairs,'dreambig':dreambig,'olimpiadas_us':olympiads,'congreso_estudiantes':conference,'filosofia':philosophy,'premios_unav':awards}


def regional_rounds(c,src,home):
    """La convocatoria enlazada resuelve el año de todas sus fases y sus sedes."""
    from student import document,hold,plain,save_event,key
    from campus_sources import MONTH_NUMBER
    from urllib.parse import urlsplit
    url=home[0]
    links={}
    for anchor in home[2].select('a[href]'):
        target=descubrir.public_url(anchor['href'],url)
        if not target or estilos.host(target)!=estilos.host(url):continue
        m=re.fullmatch(r'/oicat-(20\d\d)/?',urlsplit(target).path)
        if m and not anchor.find_parent('nav') and not re.fullmatch('oiCat 20[0-9]{2}',plain(anchor),re.I) and int(m[1]) in (descubrir.today().year,descubrir.today().year+1):
            links[int(m[1])]=target.rstrip('/')+'/'
    if not links:return False
    for year,target in links.items():
        doc=document(target)
        title=src['name']+' '+str(year)
        if doc[0].rstrip('/')!=target.rstrip('/') or title not in doc[1]:
            hold(c,'event',target,'regional_unconfirmed',dict(name=title))
            continue
        if programas.status_notice(c,doc):continue
        for match in re.finditer(r'\b(Classificatori|Final) \w+ (\d{1,2}) de (\w+)\b(.*?)(?= Final | Inscripcions )',doc[1]):
            phase,day,month,details=match.groups()
            try:stamp=date(year,MONTH_NUMBER[month],int(day))
            except (KeyError,ValueError):continue
            if stamp<descubrir.today():continue
            sites=[]
            for venue in re.finditer(r'presencialment a ([^()]{2,36}) \(([^()]{3,170})\)',details):
                city=geografia.canonical_city(venue[1])
                if city and venue[1] in venue[2]:sites.append((city,venue[0],venue[2].strip(),None))
            etse=re.search(r"presencialment a l.(Escola Tècnica Superior d.Enginyeria de la URV)",details)
            if etse:
                try:
                    campus=document('https://www.etse.urv.cat/ca/')
                    where=re.search(r"Escola Tècnica Superior d.Enginyeria Campus Sescelades, [^.]{3,110} 43007 Tarragona",campus[1])
                    if where and estilos.host(campus[0])=='www.etse.urv.cat':
                        sites.append(('Tarragona',where[0],etse[1],campus))
                except (ValueError,OSError) as exc:
                    hold(c,'event',target,'venue_lookup',dict(phase=phase,error=type(exc).__name__))
            if not sites:hold(c,'event',target,'regional_venue',dict(quote=match[0]))
            for city,quote,venue,geo in sites:
                name=title+' · '+phase
                item=dict(name=name,url=target,start=str(stamp),end=str(stamp),city=city,
                          listingUrl=src['index'],type='Competiciones',place=dict(venue=venue,source=target))
                fields=dict(name=(name,title),phase=(phase,phase),start=(str(stamp),match[0]),
                            end=(str(stamp),match[0]),edition=(year,title))
                fields['place.venue']=(venue,venue)
                extra=[]
                if geo:extra.append((geo,'city',city,quote))
                else:fields['city']=(city,quote)
                save_event(c,key('regional',title,phase,city),item,None,doc,fields,
                           eligibility_doc=src['audience'],reschedule=True,extra_proofs=extra)
    return True
