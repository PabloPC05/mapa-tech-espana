"""Registros universitarios y capítulos nacionales. Solo datos identificativos."""
from io import BytesIO
import re
from urllib.parse import urljoin

import ciudades
import directorio
import descubrir
import estilos
import redes
import student
from student import plain


def cells(page):
    # pypdf entrega las matrices de texto y de transformación por separado.
    result=[]
    def visit(text,cm,tm,font,size):
        text=' '.join(text.split())
        if text:
            x=tm[4]*cm[0]+tm[5]*cm[2]+cm[4]
            y=tm[4]*cm[1]+tm[5]*cm[3]+cm[5]
            result.append((x,y,text))
    page.extract_text(visitor_text=visit)
    return result


def ehu_rows(pages):
    """El número está centrado en cada fila. No cruzar páginas ni leer la columna de contacto."""
    started=False
    seen=set()
    for page in pages:
        words=[(x,y,t) for x,y,t in page if x<625]
        labels={t for _,_,t in words}
        if 'ASOCIACIONES DE ANTIGUO ESTUDIANTADO' in labels:return
        if not started:
            if 'ASOCIACIONES DE ESTUDIANTES' not in labels:raise ValueError('Falta la sección estudiantil')
            started=True
        if not {'Nº','Nombre de asociación','Domicilio Social'}<=labels:
            raise ValueError('Columnas de EHU desconocidas')
        anchors=[(y,m[1],m[2]) for x,y,t in words if 65<x<95 and
                 (m:=re.fullmatch(r'(EHU/\d+/\d{4})(?: (.+))?',t))]
        if not anchors or len({y for y,_,_ in anchors})!=len(anchors):
            raise ValueError('Filas de EHU ambiguas')
        for y,code,inline in anchors:
            if code in seen:raise ValueError('Número repetido')
            seen.add(code)
            def column(left,right):
                return ' '.join(t for x,h,t in sorted(words,key=lambda row:-row[1])
                    if t not in ('Nombre de asociación','Domicilio Social') and left<x<right and abs(y-h)<26 and
                    sum(abs(other-h)<=abs(y-h) for other,_,_ in anchors)==1)
            name=inline or column(125,245)
            address=column(480,615)
            if not name or '@' in name or len(name)>170:raise ValueError('Nombre de EHU ilegible')
            hit=re.search(r'\b\d{5}[- ]+((?:Vitoria-Gasteiz|Bilbao|Leioa|Donostia))$',address)
            yield code,name,hit and hit[1]


def ehu(c,src,soup):
    from pypdf import PdfReader
    links={urljoin(src['url'],a['href']) for a in soup.select('a[href]')
           if re.search(r'Registro de Asociaciones de la EHU \( pdf\b',plain(a),re.I)
           and not a.find_parent(['nav','aside','footer','template'])}
    def allowed(url):
        return url=='https://www.ehu.eus/robots.txt' or url.startswith('https://www.ehu.eus/documents/')
    if len(links)!=1 or not next(iter(links)).startswith('https://www.ehu.eus/documents/'):raise ValueError('PDF del registro ambiguo')
    raw,url=estilos.fetch(links.pop(),binary=True,volatile=True,allow=allowed)
    if not raw.startswith(b'%PDF-'):raise ValueError('Registro sin PDF')
    pdf=PdfReader(BytesIO(raw))
    if pdf.is_encrypted or not 1<=len(pdf.pages)<=25:raise ValueError('Registro ilegible')
    for code,name,city in ehu_rows(map(cells,pdf.pages)):
        if re.search(r'ex ?alumnos|aulas de la experiencia|antiguo estudiantado',name,re.I):continue
        # Las fichas de facultad y las redes identifican capítulos por su sigla explícita.
        yield url,name,src['university'],city,code,None


def alicante(c,src,soup):
    tables=[t for t in soup.select('table') if t.tr and
            [plain(h) for h in t.tr.find_all(['td','th'])]==['Núm. de Registro',
            'Denominación de la asociación según sus estatutos','Fecha de inscripción','Situación']]
    if len(tables)!=1:raise ValueError('Registro UA sin estado')
    for row in tables[0].select('tr')[1:]:
        cols=row.find_all('td',recursive=False)
        if len(cols)!=4 or not plain(cols[0]).isdigit():raise ValueError('Fila UA incompleta')
        name,state=plain(cols[1]),plain(cols[3])
        if state.startswith('Suspendida'):
            directorio.withdraw(c,src['url'],name)
            continue
        if state!=f'Activa ({descubrir.today().year})' or not cols[1].a:continue
        # La inscripción también admite asociaciones cívicas. El Hotel del Consejo
        # ya acredita las de Erasmus y los grupos bíblicos por su nombre abreviado.
        if re.search(r'alumni|antiguos|erasmus|\bGBU\b',name,re.I):continue
        headings=[h for h in soup.select('h2') if plain(h)==name]
        if len(headings)!=1:continue
        desc=headings[0].find_next('p')
        student_led=(desc and desc.find_previous('h2') is headings[0] and
                     re.search(r'\bformada por estudiantes\b',plain(desc),re.I))
        if not student_led and not re.search(r'\bestudiantes\b|\bestudiantil\b|en formación .*delegación',name,re.I):continue
        yield src['url'],name,src['university'],None,state,None


def creup(c,src,soup):
    cards=soup.select('div[popover][id^=miembro-]')
    if not cards or not any(plain(h)==f'Miembros asociados ({len(cards)})' for h in soup.select('h2')):
        raise ValueError('Lista de consejos incompleta')
    for card in cards:
        if not (card.p and card.h2 and card.dt and card.dd and plain(card.dt)=='Siglas'):continue
        label,name=plain(card.p),plain(card.h2)
        uni=redes.institution(label)
        if label=='Euskal Herriko Unibertsitatea':uni='Universidad del País Vasco'
        if uni not in ciudades.universities():continue
        # La sigla no se comparte con las delegaciones de cada escuela.
        yield src['url'],name,uni,None,plain(card.dd),label


# Equivalencias de institución solo dentro del mapa de ELSA. Una ciudad por
# sí sola no identifica una universidad. El punto de la capital no prueba sede.
SCHOOLS={
    'IE University':'IE University','CUNEF':'CUNEF Universidad','ICADE':'Universidad Pontificia Comillas',
    'UAX':'Universidad Alfonso X el Sabio','UC3M':'Universidad Carlos III de Madrid',
    'UCM':'Universidad Complutense de Madrid','Nebrija':'Universidad Nebrija',
    'UAO CEU':'Universitat Abat Oliba CEU','ESADE':'Universitat Ramon Llull',
    'UB':'Universitat de Barcelona','UPF':'Universitat Pompeu Fabra','UdG':'Universitat de Girona',
    'UV':'Universitat de València','US':'Universidad de Sevilla','Loyola':'Universidad Loyola Andalucía',
    'USC':'Universidade de Santiago de Compostela','Deusto':'Universidad de Deusto',
    'UPV/EHU':'Universidad del País Vasco',
}


def elsa(c,src,soup):
    maps=set()
    for script in soup.select('script:not([src])'):
        match=re.search(r'const locations=\[(.*?)\];const popupEl=',script.string or '',re.S)
        if match:maps.add(match[1])
    if len(maps)!=1:raise ValueError('Mapa de grupos ambiguo')
    for city,items in re.findall(r'\{city:"([^"]+)",chapters:\[([^\]]+)\]\}',maps.pop()):
        for name in re.findall(r'\{name:"(ELSA [^"]+)"',items):
            school=name.removeprefix('ELSA ').removeprefix(city+'-')
            if school not in SCHOOLS:continue
            uni=SCHOOLS[school]
            place=city.split(' / ')[0]
            u=ciudades.universities()[uni]
            if place not in [u['mainCity'],*u.get('otherCampuses',[])]:place=None
            yield src['url'],name,uni,place,city,school


def from_census(c,uid,name,city):
    """Una red puede descubrir primero la misma sección que la facultad."""
    if not (re.search(r'\bELSA\b',name) or re.fullmatch('[A-Z]{4,}',name)
            or name.startswith('Consello do Estudantado da ')):
        return []
    matches=set()
    for ident,label,layout in c.execute("""SELECT o.id,o.name,json_extract(e.value_json,'$')
        FROM organizations o JOIN evidence e ON e.organization_id=o.id
        WHERE o.university_id=? AND e.field_path='census'
        AND (? IS NULL OR o.municipality_id IS NULL OR o.municipality_id=?)""",(uid,city,city)):
        if (layout=='elsa' and re.search(r'\bELSA\b',name) and re.search(r'\bELSA\b',label)
            or layout=='ehu' and re.fullmatch('[A-Z]{4,}',name) and re.search(r'\b'+name+r'\b',label)
            or layout=='creup' and (name.startswith(label+' da ') or c.execute(
                """SELECT 1 FROM evidence WHERE organization_id=? AND field_path='acronym'
                   AND json_extract(value_json,'$')=?""",(ident,name)).fetchone())):
            matches.add(ident)
    return list(matches)


def ingest(c,src,doc):
    base,text,soup=doc
    scope=src['scope']
    if base!=src['url'] or scope not in text:raise ValueError('Censo sin ámbito')
    layout=src['census']
    reader={'elsa':elsa,'creup':creup,'ua':alicante,'ehu':ehu}[layout]
    previous=c.execute("""SELECT count(DISTINCT organization_id) FROM evidence
        WHERE source_url=? AND field_path='census'""",(base,)).fetchone()[0]
    seen=set()
    for url,name,uni,city,state,label in reader(c,src,soup):
        if not 2<=len(name)<=170 or re.search(r'@|://',name):continue
        if layout in ('ua','creup') and name not in text:raise ValueError('Falta el nombre')
        uid=student.university(c,uni)
        candidates=[]
        for ident,other in c.execute('SELECT id,name FROM organizations WHERE university_id=?',(uid,)):
            if (estilos.norm(name)==estilos.norm(other)
                or layout=='elsa' and re.search(r'\bELSA\b',other)
                or layout=='creup' and (other==state or other.startswith(name+' da '))
                or layout=='ehu' and ((re.fullmatch('[A-Z]{4,}',other) and re.search(r'\b'+other+r'\b',name))
                    or (other.startswith('ELSA ') and name.startswith(other+' ')))):
                candidates.append(ident)
        if len(candidates)>1:raise ValueError('Más de una identidad en el mismo centro')
        selector={'elsa':'locations[].chapters[].name','ehu':state+' / Nombre de asociación'}.get(layout)
        ident=student.organization(c,(url,name,selector),name,src['kind'],name,uni,ident=next(iter(candidates),None))
        if ident in seen:raise ValueError('Ficha repetida en el censo')
        seen.add(ident)
        student.proof(c,'organization',ident,(base,scope,None),'census',layout,scope)
        field={'ehu':'registration','elsa':'campus','creup':'acronym','ua':'directory_status'}[layout]
        source={'elsa':'locations[].city','ehu':'Nº'}.get(layout)
        student.proof(c,'organization',ident,(url,state,source),field,state,state)
        if layout=='ehu':
            c.execute('UPDATE organizations SET source_url=? WHERE id=? AND source_url LIKE ?',
                      (url,ident,'https://www.ehu.eus/documents/%'))
        if label:student.proof(c,'organization',ident,(url,label,selector),'university',uni,label)
        if city:
            quote=state if layout=='elsa' else city
            field='locations[].city' if layout=='elsa' else state+' / Domicilio Social'
            ciudades.assign(c,ident,city,(url,quote,field),quote)
    if len(seen)<2 or len(seen)*2<previous:raise ValueError('Censo vacío o parcial')
