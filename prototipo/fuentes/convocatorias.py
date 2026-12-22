"""De los índices a la convocatoria original. El índice nunca acredita sede ni público."""
from datetime import datetime,timedelta
from zoneinfo import ZoneInfo
import json
import re
from urllib.parse import urlsplit,parse_qsl,urlencode
from defusedxml import ElementTree

import descubrir,estilos,evidencia,geografia,panorama,programas,rastreo,symposium

SOURCES={'hack_directory','school_visits','fp_sitemap','stem_programs','school_news'}
RANGE=r'\d{1,2}\s*[-–—]\s*\d{1,2} (?:de )?[a-záéíóú]+ (?:de )?20\d\d'
STOP=re.compile(r'\b(?:cancelad[ao]|aplazad[ao]|anulad[ao]|pospuest[ao]|postponed|cancelled|canceled|en preparación|fecha por confirmar)\b',re.I)


def local_stamp(value,record,zone=None):
    if not value:return None
    stamp=datetime.fromisoformat(value)
    if stamp.tzinfo:
        town=geografia.event_place(record)[0]
        coords=geografia.coords(town,{}) if town else None
        zone=zone or ('Atlantic/Canary' if coords and coords[1]<30 else 'Europe/Madrid')
        stamp=stamp.astimezone(ZoneInfo(zone))
    return stamp.date().isoformat()


def domain(url):
    return estilos.host(url).removeprefix('www.')


def identity(url):
    """Joomla expone el mismo artículo de URJC en varios menús."""
    part=urlsplit(url)
    host=(part.hostname or '').removeprefix('www.')
    host={'lu.ma':'luma.com','eventbrite.es':'eventbrite.com'}.get(host,host)
    path=part.path.rstrip('/')
    if host.startswith('eventos.') or host.endswith('.symposium.events'):
        path=re.sub(r'^/agenda/show_event/(\d+)/',r'/\1/detail/',path)
    if host=='eventbrite.com' and path.startswith('/e/'):
        ticket=re.search(r'(?:/|-)(\d+)$',path)
        if ticket:path='/e/'+ticket[1]
    if host=='urjc.es' and re.fullmatch(r'\d+-[\w-]+',path.split('/')[-1]):
        path='/'+path.split('/')[-1]
    query=urlencode([(k,v) for k,v in parse_qsl(part.query,keep_blank_values=True)
                     if not k.lower().startswith('utm_') and k.lower() not in ('gclid','fbclid')])
    return host,path,query


def review(c,url,reason,data=None):
    from student import hold
    hold(c,'event',url,reason,data or {})


def evidence_fields(row):
    # Cada selector apunta al dato original, antes de normalizar la ficha.
    paths={'start':'startDate','end':'endDate','name':'name','eligibility':'description',
           'city':'location.address.addressLocality','place':'location',
           'registration':'offers','organizer':'organizer','sponsors':'sponsor',
           'startAt':'startDate','endAt':'endDate'}
    for field,path in paths.items():
        value=row
        for step in path.split('.'):
            value=value.get(step) if isinstance(value,dict) else None
        if value is not None:yield field,path,json.dumps(value,ensure_ascii=False,sort_keys=True)



def save(c,source,doc,title,locality,when,audience,*,category='Hackathons',city=None,
         place=None,slot=False,structured=None):
    """Una convocatoria repetida respalda la misma sesión, sin sustituir sus datos curados."""
    from student import save_event,proof,key,hold,town,supplement
    url,text,soup=doc
    start,end=evidencia.interval(when)
    if structured:
        event,row=structured
        end=evidencia.interval(event['end'])[1]
    today=descubrir.today()
    city=city or geografia.canonical_city(locality)
    if not city or not town(c,city) or end<today or start>today+timedelta(days=550):return
    if source.get('editions'):
        candidates=[(a,b,proof) for a,b,proof in source['editions'] if a==str(start) and b in (None,str(end))]
        if not candidates:return hold(c,'event',url,'directory_dates',dict(start=str(start),end=str(end)))
        source=dict(source,trail=[entry[2] for entry in candidates])
    elif source.get('start') and (str(start)!=source['start'] or source.get('end') not in (None,str(end))):
        return hold(c,'event',url,'directory_dates',dict(start=str(start),end=str(end)))
    fields=dict(name=(title,title),eligibility=('audience',audience),city=(city,locality),
                start=(str(start),when),end=(str(end),when))
    item=dict(name=title,url=url,city=city,type=category,start=str(start),end=str(end))
    anchor=None
    if structured:
        item.update(event)
        fields={}
        item.pop('listingUrl',None)
        for key_name in ('start','end','name','city','eligibility','place','registration','organizer','sponsors','startAt','endAt'):
            if key_name=='eligibility':fields[key_name]=('audience',audience)
            elif item.get(key_name):fields[key_name]=(item[key_name],text)
    else:
        if place:
            item['place']=dict(venue=place,source=url)
            fields['place.venue']=(place,place)
        anchor=rastreo.registration(soup,url)
        if anchor:item['registration']=dict(url=anchor[0],source=url)
    proof_args=list(source['trail'])
    if structured:
        selectors={}
        for field,path,raw in evidence_fields(row):
            if field in fields:
                fields[field]=(fields[field][0],text)
                selectors[field]='Event.'+path
        if fields.keys()!=selectors.keys():raise ValueError('Campo estructurado sin selector')
        doc=(url,text,selectors)
    ident=key('convocatoria',identity(url),start.year,str(start) if slot else '')
    existing=[r for r in c.execute("SELECT id,source_url,start,end,payload,status FROM events WHERE id<>? AND (status='active' OR start=?)",(ident,str(start)))
              if identity(r['source_url'])==identity(url) and json.loads(r['payload']).get('city')==city]
    if existing:
        match=[r for r in existing if (r['start'],r['end'])==(str(start),str(end))]
        if len(match)==1 and match[0]['status']!='active':
            return hold(c,'event',url,'inactive_collision',dict(id=match[0]['id'],start=str(start)))
        if len(match)==1:
            # No adjuntar al editorial valores calculados que difieren de su contenido.
            for args in source['trail']:supplement(c,'event',match[0]['id'],*args)
            return
        if not slot and any((r['start'] or '')[:4]==str(start.year) for r in existing):
            return hold(c,'event',url,'ambiguous_edition',dict(start=str(start),city=city))
    prior=c.execute("SELECT payload FROM events WHERE id=? AND status='active'",(ident,)).fetchone()
    if prior:
        before=json.loads(prior[0])
        if identity(before['url'])==identity(url):item['url']=before['url']
        # La ausencia de una inscripción o una sede comprobada antes es un cambio a revisar.
        if before.get('sponsors') and not item.get('sponsors'):
            # No son propiedad del índice. Mantener el valor aprobado y sus pruebas previas.
            item['sponsors']=before['sponsors']
        protected={'registration','place','organizer','startAt','endAt'}
        if any(before.get(k) and not item.get(k) for k in protected):
            return review(c,url,'missing_fields',dict(id=ident))
        if any(k not in item['registration'] for k in before.get('registration') or {}):
            return review(c,url,'missing_registration_fields',dict(id=ident))
    if structured:
        from student import json_quote
        proof_args.append(((url,text,None),'eligibility','audience',json_quote(text,audience)))
    if save_event(c,ident,item,None,doc,fields,extra_proofs=proof_args):
        rastreo.signup(c,ident,url,item,anchor)


def structured_event(c,src,url,row,raw):
    """Validar la ficha enlazada, no el JSON-LD del agregador."""
    if row.get('url') and identity(row['url'])!=identity(url):return
    status=str(row.get('eventStatus','')).split('/')[-1]
    if status in ('EventCancelled','EventPostponed'):
        from student import change
        return change(c,None,url,row,status,(url,raw,'Event.eventStatus'))
    if (status!='EventScheduled' or
        str(row.get('eventAttendanceMode','')).split('/')[-1]!='OfflineEventAttendanceMode'):
        return review(c,url,'status_review')
    if not isinstance(row.get('location'),dict):return
    address=row['location'].get('address') or {}
    if not isinstance(address,dict) or geografia._country(address.get('addressCountry')) not in geografia._COUNTRIES:return
    description=row.get('description') or ''
    if not isinstance(description,str):return
    if re.search(r'\b(?:professionals?|profesionales|perfiles técnicos|anyone|everybody|everyone|cualquier persona|todos los públicos)\b',
                 description,re.I):return review(c,url,'mixed_audience')
    audience=re.search(r'\bbrings together (?:university )?students who\b',description,re.I) or symposium.audience_match(description)
    if not audience:return
    item=panorama.session(row,url,dict(kind='luma' if domain(url) in ('luma.com','lu.ma') else 'radar',url=url))
    if not item or not item.get('end') or not row.get('endDate'):return
    item.update(start=local_stamp(row['startDate'],row),end=local_stamp(row['endDate'],row))
    if item['end']<item['start']:return
    if not row.get('offers'):item.pop('registration',None)
    if not re.search(r'hacka(?:th|t)[oó]n|game jam|\bCTF\b',item['name'],re.I):return
    item['type']='CTF' if panorama.CTF.search(item['name']) else 'Hackathons'
    town=address.get('addressLocality','')
    if not town or geografia.canonical_city(town)!=item['city']:return
    save(c,src,(url,raw,'application/ld+json Event'),item['name'],town,item['start'],
         audience[0],structured=(item,row))


def student_call(c,src,doc,group):
    """Retener una edición identificable aunque falte el municipio o la entidad acreditada."""
    from student import plain
    url,_,soup=doc
    data=dict(quote=group[0],source=url)
    dates={}
    for node in soup.select('h1,h2,h3,time'):
        label=plain(node)
        try:
            a,b=evidencia.interval(label)
        except (ValueError,KeyError):continue
        if b>=descubrir.today():dates[(str(a),str(b))]=label
    if len(dates)==1:
        (start,end),quote=next(iter(dates.items()))
        matched=[trail for a,b,trail in src.get('editions',()) if a==start and b in (None,end)]
        if src.get('editions') and not matched:return review(c,url,'directory_dates',dict(data,start=start,end=end,dates=quote))
        data.update(start=start,end=end,dates=quote)
        if soup.title:data['heading']=plain(soup.title)[:200]
    review(c,url,'student_organizer',data)


def detail(c,src,doc):
    from student import plain,hold
    url,text,soup=doc
    if domain(url)!=domain(src['url']):raise ValueError('Cambio de dominio de convocatoria')
    kind=src['index']
    if kind=='hack_directory':
        events=list(panorama.with_source(str(soup)))
        if len(events)>1:return review(c,url,'shared_event_page')
        if events:
            group=re.search(r'organizad[oa] por (?:alumnos|estudiantes) [^.]{3,170}',text,re.I)
            if group:
                review(c,url,'student_organizer',dict(quote=group[0],source=url))
            return structured_event(c,src,url,*events[0])
    headings=[plain(h) for h in soup.select('h1,h2') if re.search(r'hack|tech challenge',plain(h),re.I)]
    title=headings[0] if len(headings)==1 else None
    if STOP.search(text):
        # Un pie de condiciones no equivale a un aviso de retirada.
        if title and (STOP.search(title) or re.search(r'(?:estado|evento|convocatoria)\s*[:–-]?\s*(?:cancelad[ao]|aplazad[ao]|anulad[ao]|pospuest[ao])\b',text,re.I)):
            return rastreo.review_status(c,url,text,name=title)
        if not re.search(r'\b(?:si|en caso de que) (?:el evento|la convocatoria) (?:es|fuera|fuese|sea) cancelad[oa]',text,re.I):
            return review(c,url,'status_review')
    if kind=='hack_directory':
        group=re.search(r'organizad[oa] por (?:alumnos|estudiantes) [^.]{3,170}',text,re.I)
        if group:student_call(c,src,doc,group)
        if not title or not re.search(r'\bhackathon\b',text,re.I):return
        session=re.search('('+RANGE+r') (?:[A-Z]{2,6} · )?Campus de ([\wáéíóúñ-]+)\b',text,re.I)
        audience=re.search(r'Estudiantes que pasan (?:\w+ )?días? en el campus de (\w+)',text,re.I)
        if not audience:audience=symposium.audience_match(text)
        if session and audience and (not audience.groups() or session[2].casefold()==audience[1].casefold()):
            save(c,src,doc,title,session[2],session[1],audience[0])
    elif kind=='school_visits' and title:
        block=re.search(r'Fechas:\s*(.{1,350}?) Horario:',text)
        venue=re.search(r'((?:Vivero de Empresas|Centro de Innovación|Campus) de ([\w -]+))\.',text)
        scope=re.search(r'diseñado para que los estudiantes, principalmente de bachillerato y ciclos formativos',text,re.I) or symposium.audience_match(text)
        if not (block and venue and scope):return
        for match in re.finditer(r'('+programas.DATE+r')\s+LIBRE\b',block[1],re.I):
            save(c,src,doc,title,venue[2],match[1],scope[0],place=venue[1],slot=True)
    elif kind=='fp_sitemap' and title:
        match=re.search(re.escape(title)+r' ('+programas.DATE+r') ([^.!?]{2,60}) ([A-ZÁÉÍÓÚ][\w-]+) Inscríbete',text)
        scope=re.search(r'hackathon que estudiantes de FP\b',text,re.I)
        if match and scope:save(c,src,doc,title,match[6],match[1],scope[0],place=match[5])
    elif kind=='school_news' and title:
        session=re.search(r'Gran Final ('+RANGE+r') Presencial, ([\w ]+), (\w+)',text,re.I)
        scope=re.search(r'(?:está )?dirigido a estudiantes\b',text,re.I)
        if session and scope and re.search(r'Gran Final Fin de semana '+RANGE+r' Hackathon',text,re.I):
            city=geografia.canonical_city(session[2]+' de '+session[3]) or geografia.canonical_city(session[2])
            save(c,src,doc,title,session[2],session[1],scope[0],city=city)
    elif kind=='stem_programs':
        session=re.search('('+programas.DATE+r') GRAN FINAL en ([\w -]+)\.',text,re.I)
        scope=re.search(r'A estudiantes desde .{1,50} FP y Universidad',text,re.I)
        if not (session and scope and src['title'] in text):return
        follow(c,src,doc,lambda a:plain(a).startswith('WEB OFICIAL'),finish,
               dict(stamp=session[1],city=session[5],title=src['title']),limit=1)


def finish(c,src,doc):
    url,text,soup=doc
    if domain(url)!=domain(src['url']):raise ValueError('Cambio del sitio oficial')
    if programas.status_notice(c,doc):return
    if STOP.search(text):return review(c,url,'status_review')
    if src['stamp']+' GRAN FINAL en '+src['city'] not in text:return
    scope=re.search(r'dirigido a alumnos de .{1,45}Bachillerato, FP',text,re.I)
    if not scope or src['title'] not in text:return
    save(c,src,doc,src['title'],src['city'],src['stamp'],scope[0],
         category='Competiciones')


def queued(source,page,target,raw,selector,extra):
    proof=((page,raw,selector),'discovery.url',target,raw)
    return dict(adapter='convocatoria',index=source.get('index',source['adapter']),url=target,parent=page,
                trail=[*source.get('trail',()),proof],**extra)


def follow(c,source,doc,accept,process,extra=None,limit=5,own=False):
    from student import each
    url,_,soup=doc
    links={}
    for anchor in soup.select('a[href]'):
        if not accept(anchor):continue
        target=descubrir.public_url(anchor['href'],url)
        if not target or own and domain(target)!=domain(url):continue
        data=extra(anchor) if callable(extra) else extra or {}
        links[target]=queued(source,url,target,str(anchor),'a[href]',data)
    if links:
        work={k:(0,dict(s,id=url)) for k,s in links.items()}
        each(c,rastreo.batch(c,{url:work},limit=limit),process,nested=True)


def school_topic(text):
    import charlas
    return (charlas.TALK.search(text) or charlas.AI.search(text) or
            re.search(r'\b(?:tech challenge|hacka(?:th|t)[oó]n|data(?:th|t)[oó]n|ctf|taller(?:es)?|obradoiros?|workshops?|meetups?)\b',text,re.I))


def article(c,src,doc):
    if domain(doc[0])!=domain(src['url']):raise ValueError('Cambio de boletín')
    from student import hold,plain
    body=doc[2].select_one('article,main,[role=main]') or doc[2]
    title=plain(body.find('h1') or doc[2].find('title') or body)[:200]
    topic=school_topic(title) or school_topic(src['url'].replace('-',' '))
    if topic:
        hit=re.search(r'.{0,80}(?:alumnado|alumnos|estudiant|estudant|universitari|graos?|grados?|m[aá]ster).{0,170}',plain(body),re.I)
        hold(c,'event',doc[0],'school_news_review',dict(title=title,source=src.get('parent'),
             quote=hit[0] if hit else title,link=src.get('trail',[])[-1][-1] if src.get('trail') else None))
    follow(c,src,doc,lambda a:bool(re.search(r'(techchallenge|hackathon|hacka?ton)',a['href'],re.I)),detail)


def news(c,src,doc):
    from student import plain
    follow(c,src,doc,lambda a:bool(school_topic(plain(a)))
           and '/noticias/' in a['href'],article,own=True)


def index(c,src,doc):
    from student import each,plain
    url,raw,soup=doc
    if domain(url)!=domain(src['url']):raise ValueError('Cambio de directorio')
    kind=src['adapter']
    if kind=='school_visits':
        return follow(c,src,doc,lambda a:bool(re.match('hackathon',plain(a),re.I)),detail,own=True)
    if kind=='stem_programs':
        return follow(c,src,doc,lambda a:bool(re.search(r'Robotics Challenge',plain(a),re.I)),
                      detail,lambda a:dict(title=plain(a)),own=True)
    if kind=='school_news':
        news(c,src,doc)
        return follow(c,src,doc,lambda a:bool(re.fullmatch(r'/es/rss\?page=[1-3]',a['href'])),news,own=True)
    links={}
    if kind=='fp_sitemap':
        tree=ElementTree.fromstring(raw)
        if tree.tag.split('}')[-1]!='urlset':raise ValueError('Índice FP no reconocido')
        for node in tree.findall('./{*}url'):
            target=node.findtext('{*}loc') or ''
            if not descubrir.public_url(target,url) or domain(target)!=domain(url):continue
            if not re.search('/hackathon-',target):continue
            updated=(node.findtext('{*}lastmod') or '')[:10]
            if updated>=str(descubrir.today()-timedelta(days=365)):
                links[target]=queued(src,url,target,ElementTree.tostring(node,encoding='unicode'),'url/loc',{})
    else:
        found=False
        for script in soup.select('script[type="application/ld+json"]'):
            try:data=json.loads(script.string or '')
            except ValueError:continue
            if not isinstance(data,dict) or data.get('@type')!='ItemList':continue
            if not isinstance(data.get('itemListElement'),list):continue
            found=True
            for el in data['itemListElement']:
                row=el.get('item') if isinstance(el,dict) else None
                if not isinstance(row,dict) or row.get('@type')!='Event':continue
                try:
                    if row['eventStatus'].split('/')[-1]!='EventScheduled':continue
                    if row['eventAttendanceMode'].split('/')[-1]!='OfflineEventAttendanceMode':continue
                    if geografia._country(row['location']['address'].get('addressCountry')) not in geografia._COUNTRIES:continue
                    target=descubrir.public_url(row['offers']['url'],url)
                    start=local_stamp(row['startDate'],row)
                    if not target or not start or not str(descubrir.today())<=start<=str(descubrir.today()+timedelta(days=365)):continue
                    if not re.search(r'hack|ctf',row['name'],re.I):continue
                    # Una pantalla de acceso no es una convocatoria pública.
                    if domain(target).startswith(('os.','auth.','login.','accounts.')):continue
                    if domain(target) in ('airtable.com','forms.gle','forms.cloud.microsoft','tally.so'):continue
                    end=local_stamp(row.get('endDate'),row)
                    entry=queued(src,url,target,json.dumps(row,ensure_ascii=False),'ItemList.item.offers.url',
                                 dict(start=start,editions=[]))
                    retained=links.setdefault(target,entry)
                    retained['editions'].append((start,end,entry['trail'][0]))
                    retained['start']=min(start,retained['start'])
                except (KeyError,AttributeError,TypeError,ValueError):continue
        if not found:
            raise ValueError('Directorio sin datos estructurados')
    work={k:(s.get('start',''),dict(s,id=url)) for k,s in links.items()}
    each(c,rastreo.batch(c,{url:work},limit=10),detail,nested=True)
