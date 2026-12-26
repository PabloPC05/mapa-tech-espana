"""Redes estudiantiles. Directorios públicos comprobados el 23-12-2026."""
from datetime import date
from urllib.parse import urlsplit
import re

import canales
import descubrir
import directorio
import estilos
import geografia
import student

# Equivalencias de institución, nunca de colectivos. Las dos ramas UPM conservan
# el nombre de centro y su clave original. No recortar sufijos arbitrarios.
UPM='Universidad Politécnica de Madrid'
UPC='Universitat Politècnica de Catalunya'
UPV='Universitat Politècnica de València'
BEST_UNIVERSITIES={
    'Technical University of Madrid':UPM,
    'Technical University of Catalonia':UPC,
    'Polytechnic University of Valencia':UPV,
    'Las Palmas of Gran Canaria University':'Universidad de Las Palmas de Gran Canaria',
    'University of Valladolid':'Universidad de Valladolid',
    'Universidad Carlos III de Madrid':'Universidad Carlos III de Madrid',
}
ALIASES={estilos.norm(label):name for label,name in {
    **BEST_UNIVERSITIES,
    'Universidad Politécnica de Valencia':UPV,
    'Universidad Politécnica de Cataluña':UPC,
    'Universidad Politécnica de Madrid. ETSIT':UPM,
    'Universidad Politécnica de Madrid. Campus Sur':UPM,
    'Autonomous University of Madrid':'Universidad Autónoma de Madrid',
}.items()}


def institution(name):
    import cobertura
    return cobertura.lookup()[1].get(estilos.norm(name)) or ALIASES.get(estilos.norm(name),name)


def ceune(c,doc):
    """El estado es un filtro del directorio, no el año de inscripción."""
    url,text,soup=doc
    if 'asociaciones sectoriales de estudiantes universitarios' not in text:return
    for grid in soup.select('main .awsm-grid-wrapper'):
        labels={student.plain(t):t['data-rel'] for t in grid.select('.awsm-filter-btn[data-rel]')}
        active,inactive=labels.get('[Activa]'),labels.get('[Inactiva]')
        if not active or not inactive or active==inactive:continue
        for card in grid.select('.awsm-grid-card'):
            title=card.select_one('.awsm-personal-info h3')
            if not title:continue
            name=student.plain(title)
            if inactive in card['class'] and active not in card['class']:
                directorio.withdraw(c,url,name)
                continue
            if active not in card['class'] or inactive in card['class']:continue
            if not re.search(r'\b(?:Estudiantes|Alumnos)\b',name,re.I) or len(name)>170:continue
            if 'inactiva' in student.plain(card).lower():continue
            ident=student.organization(c,doc,name,'Representación estudiantil',name,
                                       ident='ritsi' if name.endswith(' – RITSI') else None)
            raw=str(grid.find(attrs={'data-rel':active}))+str(card).split('>',1)[0]+'>'+str(title)
            selector=f'.awsm-filter-btn[data-rel="{active}"], .awsm-grid-card.{active} h3'
            student.proof(c,'organization',ident,(url,raw,selector),'scope','[Activa]',raw)
            yield ident,name,card.select_one('.awsm-social-icons a[href]:has(i.awsm-icon-link)'),url


REPRESENTATIVE=re.compile(r"^(?:(?:consejo|delegación|junta) de (?:estudiantes|alumnos)|"
                          r"(?:consell|delegació) d['’](?:estudiants|alumnes))\b",re.I)


def ceet(c,doc):
    url,text,soup=doc
    if 'CEET' not in text:return
    for card in soup.select('.tmm_socios .tmm_member'):
        fields=[card.select_one(cls) for cls in ('.tmm_names','.tmm_job','.tmm_desc')]
        if not all(fields):continue
        title,school,uni=map(student.plain,fields)
        if not REPRESENTATIVE.match(title) or not school or not uni.startswith(('Universidad','Universitat','Universidade')):continue
        # Dos delegaciones de alumnos de la UPM, dos escuelas distintas.
        name=' '.join((title,school,uni))
        if len(name)>170 or name not in text:continue
        ident=student.organization(c,doc,name,'Representación estudiantil',name,uni)
        link=card.select_one('.tmm_scblock a[href]:has(img[src$="/website.png"]), a[href]:has(> .tmm_photo)')
        yield ident,name,link,url


def best(c,doc):
    # Sin semilla: https://www.best.eu.org/terms.jsp prohíbe la extracción automática sin permiso escrito.
    # Volver a activarla exige ese permiso.
    url,text,soup=doc
    if 'Local BEST Groups' not in text:return
    for card in soup.select('section.lbg'):
        fields={student.plain(t):t.find_next_sibling('dd') for t in card.select('dt')}
        school=fields.get('University:')
        if not school or not card.h4:continue
        uni=BEST_UNIVERSITIES.get(student.plain(school))
        quote=student.plain(card.h4)
        if not uni or not quote.startswith('Local Group '):continue
        label=quote.removeprefix('Local Group ')
        city={'Madrid Carlos III':'Madrid','Las Palmas':'Las Palmas de Gran Canaria','Valencia':'València'}.get(label,label)
        name='BEST '+label
        # BEST admite un único grupo por universidad. UPM y FIB usan el nombre largo y la UVa solo las siglas.
        uid=student.university(c,uni)
        matches=[row[0] for row in c.execute('SELECT id,name FROM organizations WHERE university_id=?',(uid,))
                 if re.fullmatch(r'BEST(?: \(Board of European Students of Technology\))?(?: '+re.escape(label)+')?',row[1])]
        ident=student.organization(c,doc,name,'Asociación estudiantil',quote,uni,city,
                                   ident=matches[0] if len(matches)==1 else None)
        student.proof(c,'organization',ident,doc,'university',uni,student.plain(school))
        home=fields.get('Homepage:')
        yield ident,name,home and home.find('a',href=True),url


def euroavia(c,doc):
    url,text,soup=doc
    if not soup.h1 or student.plain(soup.h1)!='Country: Spain' or 'European Association of Aerospace Students' not in text:return
    for a in soup.select('h2.entry-title a[href]')[:12]:
        link=directorio.target(a,url)
        city=student.plain(a)
        if not link or not re.fullmatch(r'https://euroavia\.eu/lg/[a-z-]+/',link) or not student.town(c,city):continue
        detail=student.read({'url':link})
        if isinstance(detail,Exception):
            student.hold(c,'organization',link,'channel_unavailable',{'error':type(detail).__name__})
            continue
        final,body,page=detail
        if final!=link or list(map(student.plain,page.select('h2')[:2]))!=['AS',city] or 'Spain' not in body:continue
        # El directorio local de la UPV ya acredita la misma sede como EUROAVIA.
        uni=UPV if UPV in body else None
        name='EUROAVIA' if uni else 'EUROAVIA '+city
        ident=student.organization(c,detail,name,'Equipo estudiantil','AS '+city,uni,city)
        student.proof(c,'organization',ident,doc,'scope','Spain','Country: Spain')
        student.proof(c,'organization',ident,(url,str(a),'h2.entry-title a[href]'),'detail',link,str(a))
        yield ident,name,next((a for a in page.select('a[href]') if student.plain(a)=='Website'),None),final


ADAPTERS={'ceune':ceune,'ceet':ceet,'best':best,'euroavia':euroavia}


def ingest(c,src,doc):
    adapter=src['adapter']
    if directorio.canonical(doc[0])!=directorio.canonical(src['url']):raise ValueError('Directorio redirigido')
    previous=c.execute('''SELECT count(DISTINCT organization_id) FROM evidence
        WHERE source_url=? AND field_path IN ('name','detail','alias')''',(doc[0],)).fetchone()[0]
    sites=[]
    ids=set()
    for ident,name,a,base in ADAPTERS[adapter](c,doc):
        ids.add(ident)
        if not a or not (url:=directorio.target(a,base)) or directorio.kind(url)!='website':continue
        if estilos.host(url)=='web.archive.org' or urlsplit(url).query:continue
        # Un artículo alojado en el portal de la escuela no acredita su agenda.
        if adapter=='ceet' and urlsplit(url).path.strip('/'):continue
        if not c.execute("SELECT 1 FROM organizations WHERE id=? AND status='active'",(ident,)).fetchone():continue
        sites.append((ident,url,name,a,base))
    if not ids or len(ids)*2<previous:raise ValueError('Red estudiantil vacía o incompleta')

    def owner(name,page):
        # Hay enlaces a escuelas enteras, dominios aparcados y webs reasignadas.
        titles=[student.plain(t) for t in page.select('title,h1')]
        if adapter=='ceet':
            role=REPRESENTATIVE.match(name)[0]
            return any(estilos.norm(role) in estilos.norm(s) for s in titles)
        if adapter=='ceune':
            full,_,acronym=name.partition(' – ')
            if page.h1 and re.match(r'^Congreso\b',student.plain(page.h1),re.I):return False
            return any(estilos.norm(full) in estilos.norm(s) or
                       (acronym and re.search(r'\b'+re.escape(acronym)+r'\b',s,re.I)) for s in titles)
        return any(estilos.norm(name) in estilos.norm(s) for s in titles)

    directorio.enrich(c,doc,[],official=sites,owner=owner)


def sessions(c,src,doc):
    """Solo portales de la red. Una agenda puede anunciar actos de terceros."""
    handlers={'bestvalladolid.org':workshops,'ceet.org.es':meetings,'asambleas.ritsi.org':assembly}
    handler=handlers.get(estilos.host(doc[0]).removeprefix('www.'))
    if handler and not re.search(r'\b(?:cancelad[ao]s?|aplazad[ao]s?|pospuest[ao]s?|suspendid[ao]s?)\b',doc[1],re.I):
        handler(c,src,doc)


def workshops(c,src,doc):
    url,text,page=doc
    intro=page.select_one('.bv-page-intro')
    if src['name']!='BEST Valladolid' or not intro or not intro.h1 or not page.title:return
    if not student.plain(page.title).endswith('· Valladolid') or 'para estudiantes de la Universidad de Valladolid' not in student.plain(intro):return
    for card in page.select('article.bv-activity.wp-block-best-valladolid-event-activity[id]'):
        facts=card.select('dl.bv-activity-facts dt')
        if not card.h3 or list(map(student.plain,facts))!=['Cuándo','Dónde']:continue
        when,where=[t.find_next_sibling('dd') for t in facts]
        if not when or not where or not student.plain(where):continue
        m=re.fullmatch(r'(\d{1,2}) ([a-z]+) (20\d\d) · (?:[01]\d|2[0-3]):[0-5]\d',student.plain(when))
        if not m or not card['id'].endswith('-'+m[3]) or m[3] not in student.plain(intro.h1):continue
        try:day=date(int(m[3]),descubrir.MONTHS.index(m[2])+1,int(m[1]))
        except ValueError:continue
        if day<descubrir.today():continue
        # Una franja de inicio no equivale a la duración ni a una inscripción abierta.
        heading=card.find_previous('h2')
        category='Competiciones' if heading and student.plain(heading)=='Competición' else 'Talleres'
        item=dict(name=student.plain(intro.h1)+' · '+student.plain(card.h3),city='Valladolid',
                  start=str(day),end=str(day),type=category,url=url,sourceId='best-'+card['id'],
                  place=dict(venue=student.plain(where),source=url),organizer=src['name'])
        raw=str(page.title)+str(intro.h1)+str(card)
        canales.save(c,src,item,(url,raw,'article.bv-activity[id] dl.bv-activity-facts'))


def meetings(c,src,doc):
    url,text,page=doc
    if not src['name'].endswith(' – CEET') or 'EVENTOS PROPIOS' not in text:return
    for h in page.select('.column_attr h3'):
        title=re.fullmatch(r'(?:📅 )?PRÓXIMA CITA: ([IVXLCDM]+ [A-Z]+)',student.plain(h))
        when=h.find_next_sibling()
        if not title or not when or when.name!='h4':continue
        info=when.find_next_sibling()
        if not info or info.name!='p':continue
        place=re.fullmatch(r'(DEL \d{1,2} AL \d{1,2} DE [A-Z]+ DE 20\d\d) · ([^()]+) \(([^()]+)\)',student.plain(when))
        host=re.match(r'Organizad[ao]s? por la (Delegación de (?:Alumnos|Estudiantes)) de la ([A-Z]+) de la ([^.]+?) en colaboración con el CEET\.',student.plain(info))
        if not place or not host or estilos.norm(host[3])!=estilos.norm(place[2]):continue
        city=geografia.CITY_KEYS.get(estilos.norm(place[3]))
        try:start,end=descubrir.dated({'description':place[1]})
        except ValueError:continue
        if not city or end<descubrir.today() or not 0<=(end-start).days<=30:continue
        # El CEET colabora. La delegación organizadora debe coincidir con una
        # única ficha de socios por universidad, cargo y siglas de escuela.
        matches=[]
        for row in c.execute("""SELECT id,name FROM organizations WHERE status='active'
                AND source_url='https://ceet.org.es/socios/'"""):
            name=row['name']
            if not name.startswith(host[1]+' ') or not name.endswith(' '+host[3]):continue
            school=name[len(host[1]):-len(host[3])]
            if ''.join(w[0] for w in school.split() if w[0].isupper())==host[2]:matches.append(row)
        if len(matches)!=1:continue
        owner=matches[0]
        item=dict(name=title[1],city=city,start=str(start),end=str(end),type='Conferencias',
                  url=url,organizer=owner['name'],sourceId='ceet-'+estilos.norm(title[1]))
        raw=student.plain(h.parent)
        canales.save(c,dict(src,organization_id=owner['id']),item,(url,raw,'.column_attr h3 + h4 + p'))


def assembly(c,src,doc):
    url,text,page=doc
    # La asamblea acredita al público. Su organización local no se atribuye a RITSI.
    audience='Una asamblea de RITSI reúne a delegaciones y representantes de estudiantes de informática de toda España.'
    if src['organization_id']!='ritsi' or audience not in text:return
    for h in page.select('.et_pb_text_inner h2'):
        title=student.plain(h)
        m=re.fullmatch(r'[IVXLCDM]+ Asamblea General (?:Ordinaria|Extraordinaria) de (.+)',title)
        info=h.find_next_sibling()
        if not m or not info or info.name!='p':continue
        dates=re.match(r'(Del \d{1,2} al \d{1,2} de [a-z]+ de 20\d\d), organizada por estudiantes de ',student.plain(info))
        if not dates or not student.town(c,m[1]):continue
        try:start,end=descubrir.dated({'description':dates[1]})
        except ValueError:continue
        if end<descubrir.today() or not 0<=(end-start).days<=30:continue
        item=dict(name=title,city=m[1],url=url,start=str(start),end=str(end),type='Meetups',
                  sourceId='ritsi-'+estilos.norm(title))
        fields={k:(v,title if k in ('name','city','sourceId') else dates[1]) for k,v in item.items()
                if k in ('name','city','sourceId','start','end')}
        fields['eligibility']=('audience',audience)
        ident,old=canales.identity(c,None,item,1)
        if not ident or (old and (old['status']!='active' or ident in src.get('manual',()))):continue
        student.save_event(c,ident,item,None,doc,fields)
