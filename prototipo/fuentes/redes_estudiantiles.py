"""Secciones universitarias de redes y equipos inscritos en competiciones españolas."""
from collections import defaultdict
import json
import re

import cobertura
import ciudades
import descubrir
import directorio
import estilos
import redes
import student


def migrate(c):
    """Unificar referencias, sin recrear colectivos, proyectos, canales ni revisiones."""
    c.execute('SAVEPOINT campus')
    try:
        groups=defaultdict(list)
        for ident,name,site in c.execute('SELECT id,name,website FROM universities ORDER BY id'):
            canonical=redes.institution(name)
            if canonical in cobertura.lookup()[1].values():
                groups[canonical].append((ident,name,site))
        for name,rows in groups.items():
            ident,_,site=min(rows,key=lambda r:(r[1]!=name,r[0]!=student.key('uni',estilos.norm(name))))
            if len(rows)==1 and rows[0][1]==name:continue
            site=site or next((url for _,_,url in rows if url),None)
            c.execute('UPDATE universities SET name=?,website=? WHERE id=?',(name,site,ident))
            for old,_,_ in rows:
                if old==ident:continue
                for table in ('organizations','startups'):
                    c.execute(f'UPDATE {table} SET university_id=? WHERE university_id=?',(ident,old))
                c.execute('DELETE FROM universities WHERE id=?',(old,))
        ciudades.setup(c)
        locate_missing(c)
    except Exception:
        c.execute('ROLLBACK TO campus')
        raise
    finally:
        c.execute('RELEASE campus')


# Los nombres de escuelas solo son equivalencias dentro del campo University de FSS.
SCHOOLS={
    'UPC Manresa':(redes.UPC,'Manresa'), 'ETSEIB, UPC':(redes.UPC,'Barcelona'),
    'UPC EPSEVG':(redes.UPC,'Vilanova i la Geltrú'), 'ESEIAAT':(redes.UPC,'Terrassa'),
}
CITY={'Alicante':'Alacant','Valencia':'València','Castellón de la Plana':'Castelló de la Plana',
      'Elche':'Elx','Alcoy':'Alcoi'}
INACTIVE=re.compile(r'\b(?:inactiv[oa]|alumni|antiguos|baja|withdrawn|withdrawal|waiting list|cancelled)\b',re.I)


def participants(src,doc):
    """Última lista publicada, solo temporada en curso o anterior. No adivinar rutas."""
    year=descubrir.today().year
    links={}
    for a in doc[2].select('a[href]'):
        if student.plain(a)!='Participantes':continue
        link=directorio.target(a,doc[0])
        m=re.fullmatch(r'https://www\.eurobot\.es/eurobot-spain-(20\d\d)/participantes-\1/',link or '')
        if m and year-1<=int(m[1])<=year:links[m[1]]=link
    if not links:raise ValueError('Eurobot sin participantes recientes')
    url=links[max(links)]
    detail=student.document(url)
    if detail[0]!=url:raise ValueError('Participantes redirigidos')
    return detail,src['scope'].format(year=max(links))


def electric(doc):
    """El índice de FSG incluye todos los países. Solo títulos universitarios inequívocos."""
    markers=doc[2].select('table.overview th a[name="c-Spain"]')
    if len(markers)!=1:raise ValueError('Falta el bloque español de FSG')
    head=markers[0].find_parent('tr')
    rows=[]
    for row in head.find_next_siblings('tr'):
        if row.th:break
        rows.append(row)
    if student.plain(head)!=f'Spain {len(rows)} Teams':raise ValueError('FSG incompleto')
    for row in rows:
        fields=row.find_all('td',recursive=False)
        if len(fields)!=4 or not fields[2].a:continue
        if not re.fullmatch(r'/teams/fse/details/tid/\d+',fields[2].a.get('href','')):continue
        city,uni,name=map(student.plain,fields[:3])
        quote=student.plain(row)
        u=ciudades.universities().get(uni)
        if not u or INACTIVE.search(quote) or not 2<=len(name)<=120 or quote not in doc[1]:continue
        # FSG a veces nombra la ciudad de la universidad en lugar del campus.
        if city in uni or city not in [u['mainCity'],*u.get('otherCampuses',[])]:city=None
        yield (doc[0],quote,None),name,uni,city,quote,None


def cards(src,doc):
    network=src['studentNetwork']
    for card in doc[2].select(src['card']):
        names=card.select(src['nameSelector'])
        schools=card.select(src['schoolSelector'])
        if len(names)!=1 or len(schools)!=1:continue
        name,school=student.plain(names[0]),student.plain(schools[0])
        quote=student.plain(card)
        if not 2<=len(name)<=150 or INACTIVE.search(quote) or quote not in doc[1]:continue
        if name.casefold() in ('team','equipo','pendiente','tbd','vacante'):continue
        location=link=None
        if network=='formula':
            flag=card.select_one('td.country-cell img[alt="es"][title="Spain"]')
            if not flag or len(card.select('td.country-cell img'))!=1:continue
            school,location=SCHOOLS.get(school,(school,None))
        elif network=='eurobot':
            cells=list(map(student.plain,card.select('td')))
            heading=card.find_previous('h2')
            if not heading or student.plain(heading)!='Categoría Senior':continue
            if len(cells)!=7 or not re.fullmatch(r'S\d+',cells[1]) or cells[-1]!='✅':continue
            location=cells[4].replace(' De ',' de ')
        elif network=='ifmsa':
            m=re.fullmatch(r'(.+?) \([\w/]+\) [–-] (.+?)(?: \([^)]+\))?',school)
            if not m:continue
            school,location=m.groups()
            # Algunas fichas dan la provincia en lugar del municipio de Medicina.
            if (school,location) in {('Universidad de Alcalá de Henares','Madrid'),
                                    ('Universidad Rey Juan Carlos','Madrid'),
                                    ('Universidad Miguel Hernández','Alicante')}:
                location=None
            a=card.select_one('a.elementor-social-icon-instagram[href]')
            if a and (target:=directorio.target(a,doc[0])) and directorio.kind(target)=='instagram':
                link=target
        else:raise ValueError('Red desconocida')
        uni=cobertura.lookup()[1].get(estilos.norm(school))
        if uni:yield doc,name,uni,CITY.get(location,location),quote,link


def junior(doc):
    # Next publica los datos de las pestañas en JSON. No se ejecuta JavaScript.
    for script in doc[2].select('script'):
        raw=script.string or ''
        if not raw.startswith('self.__next_f.push(') or 'countries' not in raw:continue
        _,payload=json.JSONDecoder().raw_decode(raw.split('(',1)[1])[0]
        if not isinstance(payload,str) or '"countries":[' not in payload:continue
        countries=json.JSONDecoder().raw_decode(payload.split('"countries":',1)[1])[0]
        for country in countries:
            if country.get('name')!='Spain':continue
            for row in country['orgs']:
                name=row['name']
                schools=[x['text'] for x in row.get('lists',[]) if x.get('label')=='University']
                if len(schools)!=1 or not re.search(r'\bstudents\b',' '.join(row.get('paragraphs',[])),re.I):continue
                uni=cobertura.lookup()[1].get(estilos.norm(schools[0]))
                if schools[0]=='Esade Business & Law School':uni='Universitat Ramon Llull'
                if not uni:continue
                fragment=json.dumps(row,ensure_ascii=False)
                yield (doc[0],fragment,'countries[name=Spain].orgs[]'),name,uni,None,fragment,None


def consulting(c,src,doc):
    """El país y la dirección figuran en el índice. La ficha prueba el liderazgo estudiantil."""
    selected=[]
    for card in doc[2].select(src['card']):
        country=card.select_one('[fs-cmsfilter-field=COUNTRY]')
        if not country or student.plain(country)!='Spain':continue
        title=card.select_one(src['nameSelector'])
        address=card.select_one('.bi-details > div')
        a=card.select_one('a[href^="/branches/"]')
        if not (title and address and a):continue
        label=student.plain(title)
        street=student.plain(address)
        city=re.search(r'\b\d{5} ([^,]+)',street)
        link=directorio.target(a,doc[0])
        if not city or not link or not 2<=len(label)<=80:continue
        selected.append((label,street,city[1],link,card))
    if len(selected)>8:raise ValueError('Demasiadas fichas locales')
    for label,street,city,link,card in selected:
        detail=student.read({'url':link})
        if isinstance(detail,Exception):
            student.hold(c,'organization',link,'channel_unavailable',{'error':type(detail).__name__})
            if str(detail) in ('HTTP 403','HTTP 429'):break
            continue
        final,text,page=detail
        body=page.select_one('.branch-content')
        if final!=link or not page.h1 or student.plain(page.h1)!=label or not body:continue
        if not re.search(r'\b(?:student-led|student consultants|founded and formed by university students|'
                         r'connects talented students)\b',student.plain(body),re.I):continue
        # Excluir la junta y los contactos, que vienen a continuación.
        quote=label+' '+student.plain(body)+' Contact details '+street
        if quote not in text or '180 Degrees Consulting' not in quote:continue
        uni=cobertura.lookup()[1].get(estilos.norm(label.removesuffix(' '+city)))
        if not uni:
            # Una web ya acreditada en la universidad puede identificar una sede.
            urls={directorio.canonical(url) for a in card.select('a[href]')
                  if (url:=directorio.target(a,doc[0])) and directorio.kind(url)=='website'
                  and estilos.host(url)!=estilos.host(doc[0])}
            matches=[u for u,site in c.execute("""SELECT u.name,o.website FROM organizations o
                JOIN universities u ON u.id=o.university_id WHERE o.website IS NOT NULL
                AND o.name LIKE '180 Degrees Consulting%'""") if directorio.canonical(site) in urls]
            if len(matches)==1:uni=matches[0]
            elif urls:continue
            elif not student.town(c,CITY.get(city,city)):continue
        yield (link,quote,None),'180 Degrees Consulting '+label,uni,CITY.get(city,city),quote,None


def team_domain(block):
    """Dominio del equipo de Formula Student. Descartar buzones y servicios de correo."""
    if not re.search(r'\bf[oóò]rmula student\b',student.plain(block),re.I):return
    domains={m[1].lower() for a in block.select('a[href^="mailto:"]')
             if (m:=re.fullmatch(r'mailto:[^@?]+@([a-z0-9-]{8,}\.(?:es|cat|org|com|net))',a['href'],re.I))}
    if len(domains)==1:return domains.pop()


def prove_domain(c,ident,url,domain):
    if domain:
        student.proof(c,'organization',ident,(url,domain,'a[href^="mailto:"] (dominio del equipo)'),
                      'teamDomain',domain,domain)


def same_section(network,short,label,site,uni,team=None):
    """La sigla debe figurar expresamente y pertenecer a la misma universidad."""
    if network=='180dc':
        local=short.replace(' '+uni+' ',' ') if uni else short
        return label in ('180 Degrees Consulting','180 Degrees Consulting- 180DC',local)
    if network=='ifmsa':
        acronym,_,suffix=short.partition(' ')
        if not re.fullmatch(r'[A-Z.]{4,}',acronym):return False
        if suffix:
            # La red califica algunos comités con el acrónimo o nombre universitario.
            domains=ciudades.universities().get(uni,{}).get('domains',[])
            return label==acronym and (suffix in uni.split() or suffix.lower() in [d.split('.')[0] for d in domains])
        return (label.startswith(short+' - ') or label.endswith('('+short+')')
                or re.fullmatch(r'(?:Asociación|Associació) '+re.escape(short),label,re.I)
                or ('medicina' in label.casefold() and re.search(r' - '+re.escape(short)+r' / [A-Z]+$',label)))
    if network=='eurobot':
        return (len(short)>=8 and estilos.norm(re.sub(r'^Equipo de robótica ','',label,flags=re.I))==estilos.norm(short))
    if network!='formula':return False
    stripped=re.sub(r'^(?:Asociación(?: Estudiantil)?|Associació) ','',label,flags=re.I).split(' - ')[0].split(' (')[0]
    domain=directorio.canonical(site)[0].split('.')[0] if site else ''
    return (estilos.norm(stripped)==estilos.norm(short)
            or (re.fullmatch(r'[A-Z]{4,}',short) and label.startswith(short+' '))
            or (len(short)>=8 and estilos.norm(short) in (domain,(team or '').split('.')[0])))


def from_network(c,uid,name,city,site,team_domain=None):
    rows=c.execute("""SELECT DISTINCT o.id,o.name,json_extract(e.value_json,'$'),u.name FROM organizations o
                      JOIN evidence e ON e.organization_id=o.id AND e.field_path='network'
                      JOIN universities u ON u.id=?
                      WHERE (o.university_id=u.id OR (o.university_id IS NULL AND e.value_json='"180dc"'
                             AND o.name=? AND o.municipality_id=?))
                      AND (? IS NULL OR o.municipality_id IS NULL OR o.municipality_id=?)""",
                   (uid,name,city,city,city))
    return [ident for ident,short,network,uni in rows if same_section(network,short,name,site,uni,team_domain)]


def existing(c,network,name,uni,city):
    """Una sede sin universidad solo se contrasta por nombre y municipio exactos."""
    if network=='180dc' and not uni:
        matches=c.execute("SELECT id FROM organizations WHERE name=? AND municipality_id=?",
                          (name,student.town(c,city))).fetchall()
        if len(matches)>1:raise ValueError('Varias sedes posibles')
        return matches[0][0] if matches else None
    matches=[]
    possible=[]
    for ident,label,site in c.execute("""SELECT o.id,o.name,o.website FROM organizations o JOIN universities u
                                        ON u.id=o.university_id WHERE u.name=?""",(uni,)):
        if estilos.norm(name)==estilos.norm(label):return ident
        team=None
        if network=='formula':
            row=c.execute("""SELECT json_extract(value_json,'$') FROM evidence
                             WHERE organization_id=? AND field_path='teamDomain' ORDER BY id DESC LIMIT 1""",(ident,)).fetchone()
            if row:team=row[0]
        if same_section(network,name,label,site,uni,team):
            matches.append(ident)
        elif network=='formula' and re.search(r'\bf[oóò]rmula\b|\bracing\b|\bmotorsport\b',label,re.I):
            possible.append(ident)
    if len(matches)==1:return matches[0]
    # En la UPC compiten varios centros, explícitos en el listado.
    if matches or (possible and uni!=redes.UPC):
        raise ValueError('Identidad del equipo ambigua')


def ingest(c,src,doc):
    if directorio.canonical(doc[0])!=directorio.canonical(src['url']):
        raise ValueError('Directorio redirigido')
    network=src['studentNetwork']
    scope=src['scope']
    if network=='eurobot':
        doc,scope=participants(src,doc)
    if network=='formula' and not src.get('electric'):
        year=descubrir.today().year
        scope=next((scope.format(year=y) for y in (year,year-1)
                    if doc[2].h1 and student.plain(doc[2].h1)==scope.format(year=y)),None)
    if network=='eurobot' and (not doc[2].h1 or student.plain(doc[2].h1)!=scope):raise ValueError('Otra edición')
    if not scope or scope not in doc[1]:raise ValueError('Ámbito de la red sin confirmar')
    if network=='ifmsa':
        count=re.search(r'IFMSA-Spain está compuesta por un total de (\d+) asociaciones',doc[1])
        if not count:raise ValueError('Censo sin total de socios')
    previous=dict(c.execute("""SELECT DISTINCT o.id,o.name FROM evidence e JOIN organizations o
        ON o.id=e.organization_id WHERE e.source_url=? AND e.field_path='network' AND o.status='active'""",(doc[0],)))
    seen=set()
    if src.get('electric'):entries=electric(doc)
    elif network=='junior':entries=junior(doc)
    elif network=='180dc':entries=consulting(c,src,doc)
    else:entries=cards(src,doc)
    for source,name,uni,city,quote,link in entries:
        try:ident=existing(c,network,name,uni,city)
        except ValueError:
            if src.get('electric'):continue  # El índice histórico no resuelve alias de equipos.
            student.hold(c,'organization',doc[0],'directory_mismatch',dict(name=name,university=uni))
            continue
        mid=student.town(c,city)
        if not mid:city=None
        if ident and mid and c.execute('SELECT 1 FROM organizations WHERE id=? AND municipality_id!=?',
                                      (ident,mid)).fetchone():
            student.hold(c,'organization',doc[0],'directory_mismatch',dict(name=name,city=city))
            continue
        ident=student.organization(c,source,name,src['kind'],quote,uni,city,[link] if link else [],ident)
        seen.add(ident)
        student.proof(c,'organization',ident,(doc[0],scope,None) if src.get('electric') else doc,'network',network,scope)
        if uni and (network!='180dc' or uni in quote):
            student.proof(c,'organization',ident,source,'university',uni,quote)
        if city:student.proof(c,'organization',ident,source,'city',city,quote)
    if not seen or len(seen)*2<len(previous):raise ValueError('Red vacía o incompleta')
    # No competir en una edición no equivale a disolver el equipo.
    if network=='ifmsa':
        if len(seen)!=int(count[1]):raise ValueError('Censo parcial de comités')
        for ident in previous.keys()-seen:directorio.withdraw(c,doc[0],previous[ident])


# Solo páginas de una escuela, sede declarada o campus único. No propagar la
# dirección postal del rectorado a un directorio con varios campus.
ADDRESSES={
    'eebe.upc.edu/ca/lescola/associacions':('Barcelona','Av. Eduard Maristany, 16 08019 Barcelona'),
    'telecos.upc.edu/ca/escola/associacions':('Barcelona','C. Jordi Girona, 1-3 08034 Barcelona'),
    'www.ufv.es/vida-universitaria-sociedades-de-alumnos':('Pozuelo de Alarcón','28223 Pozuelo de Alarcón'),
    'www.uji.es/perfils/estudiantat/v2/dise/asso/formadesperestudiants':('Castelló de la Plana','12071 Castelló de la Plana'),
    'tecnun.unav.edu/estudiantes/actividades':('Donostia','Manuel Lardizabal, 13 San Sebastián 20018'),
    'esingenieria.uca.es/estudiantes/asociaciones':('Puerto Real','11519 Campus Universitario de Puerto Real'),
    'www.uab.cat/ca/enginyeria/estudiantat':('Cerdanyola del Vallès','08193 Bellaterra Cerdanyola del Vallès'),
    'www.unavarra.es/consejoestudiantes':('Pamplona','Aula 07 del Aulario Campus de Pamplona (Arrosadia)'),
    'www.unirioja.es/organos-de-gobierno/consejo-de-estudiantes/quienes-somos':('Logroño','Avda. de La Paz 93-103 26006 Logroño'),
    'www.euneiz.com/consejo-de-estudiantes-euneiz':('Vitoria-Gasteiz','Paseo de la Biosfera, nº6 01013 Vitoria-Gasteiz'),
    'www.ehu.eus/es/web/zientzia-teknologia-fakultatea/asociaciones-estudiantes':('Leioa','Facultad de Ciencia y Tecnología de Leioa'),
}

# Equivalencias de centros con recortes de las direcciones oficiales (26-12-2026).
# El directorio debe acreditar el centro exacto además de la universidad.
ETSIT=('Madrid','https://www.etsit.upm.es/escuela/informacion-general/como-llegar.html','Av. Complutense Nº 30 28040 Madrid')
SUR=('Madrid','https://www.etsist.upm.es/contacto.html','Campus Sur. C/Nikola Tesla, s/n 28031 Madrid')
TAFIRA='Las Palmas de Gran Canaria'
GRANADA=('Granada','https://www.ugr.es/universidad/campus',
         'Los 5 campus de la ciudad de Granada son: Campus Centro Campus Cartuja Campus Fuentenueva Campus Aynadamar Campus PTS')
CENTRES={
    'Escuela de Ingeniería Universidad Pompeu Fabra':('Barcelona','https://www.upf.edu/es/web/enginyeria/contacte','Tànger, 122-140 08018 Barcelona'),
    'Escuela de Ingeniería y Arquitectura Universidad de Zaragoza':('Zaragoza','https://ceeina.unizar.es/asociaciones-de-estudiantes','C/ María de Luna, Edif Betancourt - 50018 Zaragoza'),
    'Escuela Técnica Superior de Ingenieros Industriales y de Telecomunicación Universidad de Cantabria':('Santander','https://web.unican.es/departamentos/diee/informacion-general/localizacion-dpto','Avda de los Castros 46, 39005, Santander'),
    'Escuela Técnica Superior de Ingeniería y Sistemas de Telecomunicación Universidad Politécnica de Madrid':SUR,
    'Escuela Técnica Superior de Ingenieros de Telecomunicación Universidad Politécnica de Madrid':ETSIT,
    'Escuela Técnica Superior de Ingenieros de Telecomunicación Universidad de Valladolid':('Valladolid','https://directorio.uva.es/opencms/index.html?id=1016','Paseo de Belén, 15, 47011 Valladolid'),
    'Escuela Politécnica Superior Universidad de Alicante':('Sant Vicent del Raspeig','https://eps.ua.es/es/contactar.html','03690 San Vicente del Raspeig - Alicante'),
    'Escuela Técnica Superior de Ingeniería de Telecomunicación Universidad Politécnica de Cartagena':('Cartagena','https://teleco.upct.es/contacto','Plaza del Hospital, 1 30202 - Cartagena'),
    "Escola Tècnica Superior d'Enginyeria de Telecomunicació Universitat Politècnica de València":('València','https://www.upv.es/entidades/etsit/localizacion-y-planos/','Camí de Vera, s/n 46022 València'),
    'Facultad de Ciencias Físicas Universidad Complutense de Madrid':('Madrid','https://fisicas.ucm.es/','Pl. de las Ciencias, 1, Moncloa - Aravaca, 28040 Madrid'),
    'Escuela Técnica Superior de Ingenierías Informática y de Telecomunicación Universidad de Granada':GRANADA,
    'Escola de Enxeñaría de Telecomunicación Universidad de Vigo':('Vigo','https://teleco.uvigo.es/a-escola/presentacion/localizacion/','Campus Universitario de Vigo (Lagoas-Marcosende, s/n) 36310. Vigo'),
    'Escuela de Ingeniería de Telecomunicación y Electrónica Universidad de Las Palmas de Gran Canaria':(TAFIRA,'https://eite.ulpgc.es/','Campus Universitario de Tafira (35017) Las Palmas de Gran Canaria'),
    'Escuela Técnica Superior de Ingeniería de Telecomunicación Universidad de Málaga':('Málaga','https://www.uma.es/etsi-de-telecomunicacion/info/42140/otras-asociaciones/','Campus de Teatinos. 29071 Málaga'),
}
LAS_PALMAS={
    'ESCUELA DE ARQUITECTURA (ARQ)':'https://arq.ulpgc.es/la-escuela/localizacion/',
    'ESCUELA DE INGENIERÍA INFORMÁTICA (EII)':'https://www.eii.ulpgc.es/es',
    'ESCUELA DE INGENIERÍAS INDUSTRIALES Y CIVILES (EIIC)':'https://eiic.ulpgc.es/',
    'FACULTAD DE CIENCIAS DEL MAR (MAR)':'https://mar.ulpgc.es/',
    'FACULTAD DE ECONOMÍA, EMPRESA Y TURISMO (FEET)':'https://feet.ulpgc.es/',
}


def campus(url,quote,text):
    page=url.removeprefix('https://').rstrip('/')
    if page in ADDRESSES:
        city,address=ADDRESSES[page]
        if address in text:return city,url,address
    if page=='ceet.org.es/socios':
        for centre,place in CENTRES.items():
            if quote.endswith(' '+centre):return place
        # Municipio en el nombre del centro, antes de la universidad.
        m=re.search(r' de (Mérida|Cáceres|Barcelona|Gandía|Fuenlabrada|Cuenca|Elche|Linares) Universi',quote)
        if m:return {'Elche':'Elx','Gandía':'Gandia'}.get(m[1],m[1]),url,quote
    if page=='ieeespain.org/grupos/ramas-estudiantes':
        return {redes.UPM+'. ETSIT':ETSIT,redes.UPM+'. Campus Sur':SUR}.get(quote)
    if page.startswith('gdg.community.dev/gdg-on-campus-'):
        m=re.fullmatch(r'GDG on Campus .+ - ([^,]+), Spain',quote)
        if m:return CITY.get(m[1],m[1]),url,quote
    if page=='cest.ulpgc.es/delegaciones-de-estudiantes-2' and quote in LAS_PALMAS:
        address='(35017) Las Palmas de Gran Canaria' if quote.endswith('(MAR)') else '35017 Las Palmas de Gran Canaria'
        return TAFIRA,LAS_PALMAS[quote],address
    if page=='dge.ugr.es/representantes/delegaciones-centro':
        if quote.endswith(' DE CEUTA'):return 'Ceuta',url,quote
        if quote in ('FACULTAD DE CIENCIAS','FACULTAD DE CIENCIAS ECONÓMICAS Y EMPRESARIALES',
                     'E.T.S. DE ARQUITECTURA','E.T.S. DE INGENIERÍA DE CAMINOS, CANALES Y PUERTOS'):
            return GRANADA
    if page.startswith('www.upv.es/entidades/adge/') and 'estudiantes de la ETSINF' in quote:
        return 'València','https://www.upv.es/entidades/etsinf/contacto/','Camino de Vera, s/n. 46022 - València'
    if page=='delegacion.umh.es/delegaciones-de-centro':
        for label,city in (('Elche','Elx'),('Orihuela','Orihuela'),('Altea','Altea')):
            address='Campus '+label+' '+quote
            if address in text:return city,url,address
    if page=='www.udg.edu/ca/viu/participacio/associacions':
        # La dirección debe estar en la propia ficha.
        block=text.partition(quote)[2][:950].split('Tel.')[0]
        if 'Campus Montilivi 17003 Girona' in block:return 'Girona',url,'Campus Montilivi 17003 Girona'
        if 'Campus de Montilivi, Mòduls Centrals' in block:return 'Girona',url,'Campus de Montilivi, Mòduls Centrals'
    if page=='www.udc.gal/es/sape/asociacionismo/Asociacions-UDC' and re.search(r'(Facultade|Escola) de .+ da Coruña',quote):
        return 'A Coruña',url,quote
    if page=='www.uib.cat/coneix-nos/organitzacio/lauib/govern-i-organitzacio/organs-de-representacio/associacions-destudiants/llistat' and "d'Alumnes de l'EPS" in quote:
        return 'Palma','https://eps.uib.es/seraseps/activitats/olimpiada-informatica/','Cra. de Valldemossa, km 7.5. 07122 Palma'


def locate_missing(c):
    for ident,uni,label in c.execute("""SELECT o.id,u.name,e.quote FROM organizations o
            JOIN universities u ON u.id=o.university_id
            JOIN evidence e ON e.id=(SELECT max(id) FROM evidence WHERE organization_id=o.id
                AND source_url=o.source_url AND field_path='scope')
            WHERE o.status='active' AND o.municipality_id IS NULL AND e.quote IS NOT NULL"""):
        ciudades.scope(c,ident,uni,label)
    # Reutilizar la última prueba de nombre de la propia fuente. No renovar verificación.
    rows=c.execute("""SELECT o.id,o.source_url,e.quote,d.body,e.fetched_at FROM organizations o
        JOIN evidence e ON e.id=(SELECT max(id) FROM evidence WHERE organization_id=o.id
            AND source_url=o.source_url AND field_path='name')
        JOIN documents d ON d.digest=e.document_sha256
        WHERE o.status='active' AND o.municipality_id IS NULL AND e.quote IS NOT NULL""")
    for ident,url,quote,text,stamp in rows:
        locate(c,ident,(url,text,None),quote,stamp)


def locate(c,ident,doc,quote,stamp=None):
    url,text,soup=doc
    result=campus(url,quote,text)
    if result:
        city,source,address=result
        proof=source,text if source==url else address,None
    elif url=='https://consejoestudiantes.uah.es/quienes-somos/delegaciones/' and soup:
        # El listado «Todos» mezcla Alcalá y Guadalajara. Solo valen pestañas de campus.
        tabs={'campus-ciudad':'Alcalá de Henares','campus-externo':'Alcalá de Henares',
              'campus-guadalajara':'Guadalajara'}
        hits=[(key,node) for key in tabs for node in soup.select('#'+key+' .listadodelegaciones h3')
              if student.plain(node)==quote]
        if len(hits)!=1:return
        key,node=hits[0]
        city=tabs[key]
        address=str(node)
        proof=url,address,'#'+key+' .listadodelegaciones h3'
    else:return ciudades.locate(c,ident,doc,quote,stamp)
    ciudades.assign(c,ident,city,proof,address,stamp if proof[0]==url else None)
