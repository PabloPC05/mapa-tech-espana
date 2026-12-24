"""Calendarios oficiales multisede. Una identidad por competición, temporada y sede."""
from dataclasses import dataclass, field
import re
from urllib.parse import quote, urlsplit

import canales
import descubrir
import ediciones
import estilos
import evidencia
import geografia
import plataformas
import revision
import student

plain = student.plain
single = plataformas.single
PENDING = re.compile(r'\b(?:pendiente|por (?:determinar|confirmar)|próximamente|sin confirmar)\b',re.I)
STOP = re.compile(r'\b(?:cancelad[ao]|retirad[ao]|suspendid[ao]|aplazad[ao]|pospuest[ao]|se (?:cancela|aplaza|pospone|suspende))\b',re.I)


def city(address):
    """El CP inequívoco prima sobre la provincia al final de la dirección."""
    codes = set(geografia._CP.findall(address))
    if len(codes)>1:return
    options = geografia._POSTAL.get(next(iter(codes),''),set())
    if len(options)==1:return next(iter(options))
    if options:
        matches = {town for town in options if re.search(r'\b'+re.escape(town)+r'\b',address,re.I)}
        for part in re.split(r'[,;()]',address):
            local = geografia.CITY_KEYS.get(estilos.norm(geografia._CP.split(part)[0]))
            if local in options:matches.add(local)
        if len(matches)==1:return matches.pop()
    for part in re.split(r'[,;()]',geografia._CP.sub('',address)):
        town = geografia.CITY_KEYS.get(estilos.norm(part))
        if town and (not codes or town in options):return town
    # Sufijo de una dirección sin separador («… UNIBERTSITATEA Vitoria-Gasteiz»).
    if not codes:
        tail = address.split()[-1:]
        if tail and '-' in tail[0]:return geografia.CITY_KEYS.get(estilos.norm(tail[0]))


def link(doc,pattern):
    url,_,soup = doc
    return list(dict.fromkeys(target for a in soup.select('a[href]')
        if (target:=descubrir.public_url(a['href'],url)) and estilos.host(target)==estilos.host(url)
        and re.fullmatch(pattern,urlsplit(target).path) and not urlsplit(target).query))


def detail(url):
    page = student.document(url)
    if canales.canonical(page[0])!=canales.canonical(url):raise ValueError('Sede redirigida')
    return page


def anchor(doc,label,node=None):
    if node and node.get('id'):return doc[0]+'#'+node['id']
    return doc[0]+'#:~:text='+quote(label,safe='')


@dataclass
class Season:
    code: str
    year: int
    # Solo los calendarios completos y comparables acreditan una ausencia.
    complete: bool = False
    seen: set = field(default_factory=set)
    entries: dict = field(default_factory=dict)
    stops: dict = field(default_factory=dict)
    pending: dict = field(default_factory=dict)

    @property
    def prefix(self):
        return f'competicion:{self.code}:{self.year}:'

    def add(self,doc,key,name,body,dates,organizer,address,audience,*,level='escolar',
            url=None,online=False,day_quote=None,name_quote=None,org_quote=None,location=None):
        if re.search(r'\b(?:Andorra|Final Internacional)\b',name+' '+address,re.I):return
        occurrence = self.prefix+estilos.norm(key)
        if occurrence in self.seen:
            self.entries.pop(occurrence,None)
            self.stops.pop(occurrence,None)
            self.pending.pop(occurrence,None)
            self.complete = False
            return
        self.seen.add(occurrence)
        if stop:=STOP.search(body):
            statement = body.split('CONTACTO')[0].strip()
            self.stops[occurrence] = doc,statement if statement in doc[1] and len(statement)<500 else stop[0]
            return
        try:start,end = evidencia.interval(dates)
        except ValueError:return
        if start.year!=self.year or end.year!=self.year or end<descubrir.today():return
        url = url or doc[0]
        town = None if online else city(address)
        item = dict(name=name,type='Competiciones',url=url,start=str(start),end=str(end),
                    occurrence=occurrence,nivel=level,modality='online' if online else 'presencial')
        if not organizer or PENDING.search(organizer) or not audience or (
                not online and (not town or PENDING.search(address))):
            self.pending[occurrence] = item
            return
        item.update(organizer=organizer,city=town)
        date_proof = day_quote or dates
        label = name_quote or name
        fields = dict(name=(name,label),type=(item['type'],label),occurrence=(occurrence,label),
                      url=(url,ediciones.Markup(url,'URL de la convocatoria y apartado')),
                      start=(str(start),date_proof),end=(str(end),date_proof),
                      organizer=(organizer,org_quote or organizer),nivel=(level,audience),
                      eligibility=('audience',audience),modality=(item['modality'],location or address))
        if town:fields['city'] = town,location or address
        self.entries[occurrence] = doc,item,fields


def campus(name,address):
    """Sedes que dan el campus en el título y el centro en la dirección. Exigir ambos."""
    # Ver direcciones de los centros en COMPETICIONES.md. Ninguna regla por provincia.
    if address=='Universidad de la Laguna – Aulario César Manrique':return 'La Laguna'
    if address=='UNIVERSIDAD DE DEUSTO':
        if name.endswith(' – Bilbao Deusto'):return 'Bilbao'
        if name.endswith(' – Donostia'):return 'Donostia'
    if address=='MONDRAGON UNIBERTSITATEA' and name.endswith(' – Mondragón'):return 'Arrasate'


def fll(home):
    # La misma barra también enlaza todas las temporadas anteriores.
    options = set()
    for menu in home[2].select('li'):
        title = menu.find('a',recursive=False)
        if not title or not (m:=re.match(r'Temporada (?:20)?(\d\d)[/-](\d\d)\b',plain(title))):continue
        if int(m[2])!=int(m[1])+1:continue
        for url in link((home[0],'',menu),r'/eventos(?:-locales)?-[\w-]+/?'):
            if f'20{m[1]}-{m[2]}-' in url:options.add((2000+int(m[2]),url))
    audience = re.search(r'programa educativo [^.]{0,180}?jóvenes de \d+ a \d+ años',home[1],re.I)
    if len(options)!=1 or not audience:return
    (year,url), = options
    if year<descubrir.today().year:return
    page = detail(url)
    marker = f'{year-1}/{year%100:02}'
    if not re.search(r'EVENTOS LOCALES FIRST.{1,24}League '+marker,page[1],re.I):return
    scope = student.Citation(home,audience[0])
    board = Season('fll',year,complete=True)
    same_site = {}
    for card in page[2].select('.elementor-accordion-item'):
        title = single(card,'.elementor-accordion-title')
        body = single(card,'.elementor-tab-content')
        section = anchor(page,title,card.select_one('.elementor-tab-title'))
        if title.startswith('GRAN FINAL NACIONAL'):
            # No confundir los pases internacionales ni las fechas de los torneos locales.
            final = body.split('EVENTOS LOCALES')[0]
            match = re.search(r'League España '+marker+r' #\S+ ([\w áéíóúñ-]+?) [.…]+ (.+?)\s*[–-]?\s*$',final,re.I)
            if match or STOP.search(final):
                org = re.search(r'(?:Organiza|SOCIO)\s*:\s*([^.;]+)',body,re.I)
                board.add(page,'final',title,final,match[2] if match else '',org[1] if org else '',
                          match[1] if match else '',scope,url=section)
            continue
        if not title.startswith('FLL ') or re.search('Andorra|Internacional',title+' '+body,re.I):continue
        name = re.split(r'\s*[–—-]\s*(?=\d|pendiente|aplazad|cancelad|retirad|suspendid)',title,flags=re.I)[0].strip()
        partner = re.match(r'SOCIO\s*:\s*(.+?)(?= FECHA DEL EVENTO| FIRST LEGO| DIRECCI)',body,re.I)
        place = re.search(r'DIRECCI[OÓ]N DE CELEBRACI[OÓ]N\s*:\s*(.*?)(?: CONTACTO|$)',body,re.I)
        address = place[1] if place else ''
        days = {re.sub(r' \((?:Mañana|Tarde)\)$','',plain(cell),flags=re.I)
                for cell in card.select('tr td:last-child')}
        # Challenge, Explore y K8 comparten ficha. I y II tienen apartados propios.
        dates = days.pop() if len(days)==1 else ''
        if not dates or not partner or not place:board.complete = False
        head = re.search(r'(\d{1,2}) (?:de )?(\w+)$',title)
        if head and dates and not re.match(r'0?'+str(int(head[1]))+r' (?:de )?'+head[2]+r'\b',dates,re.I):
            dates = ''
            board.complete = False
        local = campus(name,address)
        location = ediciones.Markup(title+'\n'+address,'Título y dirección de la misma sede') if local else None
        board.add(page,name,name,title+' '+body,dates,partner[1] if partner else '',local or address,scope,
                  location=location,url=section,online=bool(re.match('Evento ONLINE',address,re.I)))
        occurrence = board.prefix+estilos.norm(name)
        if occurrence not in board.entries:continue
        item = board.entries[occurrence][1]
        group = (item['start'],estilos.norm(address),estilos.norm(item['organizer']))
        same_site.setdefault(group,[]).append((occurrence,body))
    # Hay temporadas con acordeones separados por modalidad. Dos turnos
    # de Challenge siguen siendo dos torneos aunque coincidan socio y local.
    for cards in same_site.values():
        if len(cards)!=2:continue
        challenge = [k for k,t in cards if 'League Challenge' in t]
        explore = [k for k,t in cards if 'League Explore' in t and 'League Challenge' not in t]
        if len(challenge)==len(explore)==1:
            board.entries.pop(explore[0],None)
            board.seen.discard(explore[0])
    return board


def eurobot(home):
    slide = single(home[2],'.tp-slide-caption')
    match = re.match(r'EUROBOT SPAIN (20\d\d)\b',slide)
    if not match or int(match[1])<descubrir.today().year:return
    board = Season('eurobot',int(match[1]))
    paths = link(home,r'/(?:inscripcion-de-equipo|eurobot-spain/(?:sede|que-es-eurobot))/')
    pages = {url.split('/')[-2]:detail(url) for url in paths}
    info = pages.get('que-es-eurobot')
    if not info:return
    audience = re.search(r'Eurobot es una competición .{1,120}primaria, secundaria, bachillerato, formación profesional y universidad\)',info[1])
    if not audience:return
    scope = student.Citation(info,audience[0])
    regional = pages.get('inscripcion-de-equipo')
    if regional and 'Elige tu sede regional' in regional[1]:
        for card in regional[2].select('article.eurobot-regional-card'):
            name = single(card,'h4')
            if not name.startswith('Eurobot ') or not re.search(r'\b(Junior|Novel)\b',plain(card)):continue
            data = dict(plain(p).split(': ',1) for p in card.select('p') if ': ' in plain(p))
            board.add(regional,name,name,plain(card),data.get('Fecha',''),data.get('Organiza',''),
                      data.get('Dirección',''),scope,url=anchor(regional,name,card))
    venue = pages.get('sede')
    if not venue:return board
    place = re.search(r'Eurobot Spain se organiza en (.+?) de la (Universidad de [^(]+?) \(([^()]+?) – [^()]+\)',venue[1])
    organizer = home[2].select_one('.tp-footer a[href$="www.uah.es"]')
    if not place or not organizer or place[2] not in home[1]:return board
    # La regional madrileña coincide con Senior. Solo la tarjeta regional acredita su fecha.
    for title in home[2].select('.tp-slide-cap-desc strong'):
        name = plain(title)
        if not (category:=re.match(r'Eurobot Spain (Junior|Senior)\b',name)):continue
        tail = slide.split(name,1)[-1].strip().split('Eurobot Spain')[0].strip()
        label = category[0]
        board.add(home,label,label,name+' '+tail,tail,place[2],place[3],scope,
                  level='escolar' if category[1]=='Junior' else 'universitario',
                  url=anchor(home,label),
                  location=student.Citation(venue,place[0]))
    board.complete = bool(regional and regional[2].select('.eurobot-regional-card')
                          and 'Final Nacional Junior' in regional[1]
                          and all(board.prefix+key in board.entries for key in ('eurobotspainjunior','eurobotspainsenior')))
    return board


def cansat(doc):
    scope = re.search(r'El desafío CanSat es una iniciativa educativa de la (Agencia Espacial Europea)\. Reta a estudiantes entre los \d+ y \d+ años',doc[1])
    if not scope:return
    board = None
    for p in doc[2].select('p'):
        body = plain(p)
        title = re.match(r'La (Final (Nacional|Autonómica|Regional) CanSat (20\d\d)(?: de [\w -]+?)?)'
                         r'(?= tendrá lugar| se (?:aplaza|cancela|pospone|suspende)| está (?:aplazada|cancelada))',body,re.I)
        if not title:continue
        if board and board.year!=int(title[3]):return
        board = board or Season('cansat',int(title[3]))
        national = title[2].lower()=='nacional'
        key = 'final' if national else title[1]
        place = re.match(r' tendrá lugar en (.+?) (?:los días|el día|el) ([^,.]+)',body[title.end():])
        if not place and not STOP.search(body):continue
        owner = re.search(r'(?:Organiza:|organizada por) ([^.,;]+)',body)
        org = owner[1] if owner else scope[1] if national else ''
        board.add(doc,key,title[1],body,place[2].strip() if place else '',org,
                  place[1] if place else '',scope[0],org_quote=org if owner else scope[0],
                  url=doc[0] if national else anchor(doc,title[1],p))
    return board


def teleco(doc):
    if 'Organiza el COITT' not in doc[1]:return
    board = None
    for node in doc[2].select('article.tg-mode'):
        title = single(node,'.tg-eyebrow')
        body = plain(node)
        audience = re.search(r'(?:ESO, Bachillerato y Ciclos Formativos|Alumnado de [^.]{1,6}\..{1,20}Bachillerato)',body)
        dates = re.search(r'\bFinal(?: Nacional)? (?:el |del )?(\d[\w ]+? (20\d\d))\b',body)
        if not dates or not audience or not title:continue
        if board and board.year!=int(dates[2]):return
        board = board or Season('teleco',int(dates[2]))
        venue = re.search(r'(?:Sede|Lugar): ([^.;]+)',body)
        # «Antes del» es un plazo de distrito. Sin sede confirmada la final queda en revisión.
        board.add(doc,title,'Teleco Games · '+title+' · Final',body,dates[1],'COITT',
                  venue[1] if venue else '',audience[0],url=anchor(doc,title,node),
                  name_quote=title,org_quote='Organiza el COITT')
    # El data-start de la lista representa la ventana de calendario, no la fecha de la prueba.
    scope = 'Para alumnado de ESO, Bachillerato y Ciclos Formativos'
    if scope in doc[1]:
        for node in doc[2].select('.tg-calendar li'):
            title = single(node,'strong')
            if not re.match(r'Fase (?:clasificatoria|local|regional) (?:de |en |[–-] )',title,re.I):continue
            dates = single(node,'time')
            try:year = evidencia.interval(dates)[0].year
            except ValueError:continue
            if board and year!=board.year:return
            board = board or Season('teleco',year)
            place = re.match(r'(?:En |Sede: )(.+?)[.]?$',single(node,'span'))
            board.add(doc,title,'Teleco Games · '+title,plain(node),dates,'COITT',
                      place[1] if place else '',scope,url=anchor(doc,title,node),
                      name_quote=title,org_quote='Organiza el COITT')
    return board


def wro(doc):
    header = single(doc[2],'h2')
    m = re.fullmatch(r'Torneos oficiales World Robot Olympiad Spain (20\d\d)',header)
    if not m or int(m[1])<descubrir.today().year:return
    board = Season('wro',int(m[1]))
    scope = None
    for table in doc[2].select('table'):
        heading = table.find_previous('h3')
        section = plain(heading).lower() if heading else ''
        if 'ya celebrados' in section:
            board.complete = bool(board.entries)
            break
        if 'internacional' in section or not plain(table).startswith('Torneo Fecha Población'):continue
        for row in table.select('tr'):
            cells = [plain(td) for td in row.select('td')]
            if len(cells)<5 or not cells[0].startswith('WRO '):continue
            label,short,town = cells[:3]
            if re.search(r'andorra|internacional',plain(row),re.I):continue
            name,_,org = label.partition(' – Organizador: ')
            name = re.split(r'\s*[-–(]\s*(?:cancelad|aplazad|suspendid)',name,flags=re.I)[0]
            day = re.fullmatch(r'(\d{1,2}(?:[-–]\d{1,2})?)/(\w+)',short)
            dates = f'{day[1]} {day[2]} {board.year}' if day else short
            try:
                if evidencia.interval(dates)[1]<descubrir.today():continue
            except ValueError:
                if not STOP.search(plain(row)):continue
            if not scope:
                about = link(doc,r'/conocenos/')
                if not about:return
                info = detail(about[0])
                proof = re.search(r'Los estudiantes, con la orientación de un entrenador, deben construir un robot',info[1])
                if not proof:return
                scope = student.Citation(info,proof[0])
            org_quote = None
            if not org and 'organizada en España' in info[1]:
                owner = re.search(r'organizada en España (?:desde \d+ )?por ([^.]+)',info[1])
                if owner:
                    org = owner[1].strip()
                    org_quote = student.Citation(info,owner[0])
            board.add(doc,name,name,plain(row),dates,org,town,scope,org_quote=org_quote,
                      url=anchor(doc,name,row),day_quote=ediciones.Markup(header+'\n'+short,'h2 + tr > td:nth-child(2)'))
    return board


def programame(home):
    # / redirige a la actividad vigente. Durante Navidad el índice /reg/ aún da 403.
    path = urlsplit(home[0]).path
    m = re.match(r'^/(20\d\d)/',path)
    if not m or int(m[1])<descubrir.today().year:return
    board = Season('programame',int(m[1]))
    pattern = rf'/{board.year}/(?:reg/(?!navidad\b)[a-z-]+|nac)/?'
    urls = link(home,pattern)
    current = re.sub(r'[a-z-]+\.php$','',path)
    pages = [home] if re.fullmatch(pattern,current) else []
    for url in urls[:6]:
        if urlsplit(url).path.rstrip('/')!=current.rstrip('/'):pages.append(detail(url))
    board.complete = 'Concursos regionales' in home[1] and bool(home[2].select('.panel-success')) and len(urls)<=6
    for page in pages:
        title = single(page[2],'.subheaderCenter h1')
        dates = single(page[2],'.subheaderRight h3')
        audience = 'ProgramaMe: Concurso de Programación para Ciclos Formativos'
        if not re.match(r'Regional (?:de |on-line)|Concurso Nacional',title) or audience not in page[1]:continue
        if not STOP.search(page[1]):
            try:
                if evidencia.interval(dates)[1]<descubrir.today():continue
            except ValueError:continue
        header = single(page[2],'.subheaderCenter h3')
        org = re.fullmatch(r'Organizado (?:en|por|desde) (?:el |la )?(.+)',header)
        address = ''
        location = None
        online = bool(re.search(r'on-?line',title,re.I))
        where = link(page,rf'/{board.year}/(?:reg/[a-z-]+|nac)/localizacion\.php')
        if not online and where and not STOP.search(page[1]):
            venue = detail(where[0])
            if (single(venue[2],'.subheaderCenter h1')==title and single(venue[2],'.subheaderRight h3')==dates
                    and single(venue[2],'.subheaderCenter h3')==header):
                address = re.split(r'\bEspaña\b',single(venue[2],'address'))[0].strip()
                location = student.Citation(venue,address)
        board.add(page,title,'ProgramaMe · '+title,page[1],dates,org[1] if org else '',
                  title if online else address,audience,level='fp',name_quote=title,location=location)
    return board


READERS = {'firstlegoleague.soy':fll,'www.wroboto.es':wro,'www.eurobot.es':eurobot,
           'programame.com':programame,'olimpiadasteleco.com':teleco,'esero.es':cansat}


def read(src):
    home = student.document(src['url'])
    host = estilos.host(src['url'])
    if estilos.host(home[0])!=host:raise ValueError('Portada redirigida a otro sitio')
    return (*home,READERS[host](home))


def also_announced(c,item,old,doc):
    """Una noticia de robótica puede incluir la regional con otro título (UPV)."""
    if not item.get('city') or item['city']!=old['city']:return False
    if item['name'].startswith('Eurobot ') and not item['name'].startswith('Eurobot Spain '):
        other = old['name']
        source = c.execute("""SELECT body FROM evidence JOIN documents ON digest=document_sha256
            WHERE event_id=? AND field_path='eligibility' AND source_url=? ORDER BY id DESC LIMIT 1""",
            (old['id'],old['source_url'])).fetchone()
        text = source[0] if source else ''
    elif old['name'].startswith('Eurobot ') and not old['name'].startswith('Eurobot Spain '):
        other,text = item['name'],doc[1]
    else:return False
    return bool(re.search(r'rob[oó]tica|eurobot',other,re.I) and re.search(
        r'\b(?:Eurobot Junior como prueba regional|sede regional del concurso Eurobot Junior)\b',text,re.I))


def duplicate(c,doc,item):
    import agregadores
    for row in c.execute("""SELECT id,name,start,end,source_url,json_extract(payload,'$.city') city
            FROM events WHERE status='active' AND start=? AND json_extract(payload,'$.city') IS ?
            AND coalesce(json_extract(payload,'$.occurrence'),'') NOT LIKE 'competicion:%'""",
            (item['start'],item['city'])):
        if canales.title_key(item['name'])==canales.title_key(row['name']):return True
        if agregadores.news_duplicate(c,item,row,doc):return True
    return False


def ingest(c,board,stats):
    if not board:return 0
    known = {r['occ']:r for r in c.execute("""SELECT id,status,status_reason,json_extract(payload,'$.occurrence') occ
        FROM events WHERE json_extract(payload,'$.occurrence') LIKE ?""",(board.prefix+'%',))}
    active = {k for k,r in known.items() if r['status']=='active'}
    missing = active-board.seen
    # Nunca tomar un rediseño, un fragmento o la temporada siguiente por una retirada.
    comparable = board.complete and board.entries and len(missing)<=max(1,len(active)//10)
    suspended = {k for k,r in known.items() if r['status']=='quarantine'
                 and str(r['status_reason']).startswith('competition_')}
    for k in active | (suspended & board.stops.keys()):
        old = known[k]
        if k in board.stops:
            doc,quote_text = board.stops[k]
            state = 'postponed' if re.search('aplaz|posp',quote_text,re.I) else 'cancelled'
            if old['status_reason']=='competition_'+state:continue
            student.proof(c,'event',old['id'],doc,'eventState',state,quote_text)
        elif comparable and k in missing:
            if old['status_reason']!='competition_missing':
                c.execute("UPDATE events SET status_reason='competition_missing',checked=? WHERE id=?",
                          (student.now(),old['id']))
                continue
            # El trigger de SQLite archiva 'missing' definitivamente. La ausencia es reversible.
            state = 'pending'
        else:continue
        c.execute("""UPDATE events SET state=?,status='quarantine',status_reason=?,checked=?,updated_at=?
            WHERE id=?""",(state,'competition_'+state,student.now(),student.now(),old['id']))
        stats['withdrawn'] += 1
    for item in board.pending.values():
        student.hold(c,'event',item['url'],'competition_incomplete',item)
        stats['review'] += 1
    for k,(doc,item,fields) in board.entries.items():
        old = known.get(k)
        if old and old['status']!='active' and not (old['status']=='quarantine'
                and str(old['status_reason']).startswith('competition_')):continue
        if not old and duplicate(c,doc,item):
            stats['duplicate'] += 1
            continue
        ident = student.save_event(c,student.key(k),item,None,doc,fields)
        if not ident:continue
        # SQLite conserva el topónimo INE; el mapa usa los alias de geografia.
        for ine,alias in geografia._NAMES.items():
            if item['city']==alias:
                c.execute('UPDATE events SET municipality_id=? WHERE id=? AND municipality_id IS NULL',
                          (student.town(c,ine),ident))
        stats['verified'] += 1
        for ticket, in c.execute(f"""SELECT ticket FROM ({revision.OPEN}) WHERE reason='competition_incomplete'
            AND json_extract(draft,'$.occurrence')=?""",(k,)).fetchall():
            revision.close(c,ticket,'verified','sistema','sede confirmada',ident)
    return len(board.entries)
