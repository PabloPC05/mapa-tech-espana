"""Municipios de las organizaciones según el SIIU, curso 2025-26."""
from collections import defaultdict
from functools import lru_cache
import json
from pathlib import Path
import re
import subprocess
import unicodedata

import cobertura
import estilos
import student

SIIU = 'https://www.ciencia.gob.es/dam/jcr:6eedf644-5ee3-4dd0-a136-f1bf858cba5d/Clasificaciones-Centros-2025.xlsx'


@lru_cache(maxsize=1)
def universities():
    return {u['name']:u for u in cobertura.census()}


@lru_cache(maxsize=1)
def centres():
    result = defaultdict(list)
    for row in json.loads(Path(__file__).with_name('centros-siiu.json').read_text()):
        result[row['siiu']].append(row)
    return result


def normalized(text):
    return ''.join(x for x in unicodedata.normalize('NFD',text.casefold()) if not unicodedata.combining(x))


def named_city(u, name, quote):
    # «Universidad de Granada» tampoco ubica al colectivo en Granada.
    if re.search(r'\b(?:universidad(?:e)?|universitat|university|unibertsitatea)\b',name,re.I):
        return
    candidates = [u['mainCity'], *u.get('otherCampuses',[])]
    if name not in quote:
        return
    hits = []
    for city in candidates:
        pattern = r'(?<!\w)'+re.escape(normalized(city))+r'(?!\w)'
        if re.search(pattern,normalized(quote)):
            hits.append(city)
    # Una ficha que abarca dos municipios no acredita una sede única.
    if len(hits)==1 and normalized(hits[0]) in normalized(name):
        return hits[0]


def school(u, label):
    # El nombre completo puede ir seguido de las siglas de la facultad.
    key = estilos.norm(re.sub(r' \([A-Z]+\)$','',label))
    for row in centres().get(u['siiu'],[]):
        if key in (estilos.norm(row['unit']),estilos.norm(row.get('label',row['unit']))):
            return row


def official(c, ident, u, centre=None):
    if centre:
        city = centre['city']
        selector = 'Código de la unidad = '+centre['code']
        fields = [u['siiu'],centre['code'],centre['unit'],city]
    elif u.get('singleCity'):
        city = u['mainCity']
        selector = 'Municipio de la unidad (único), Universidad = '+u['siiu']
        if u.get('unitCode'):
            selector = 'Código de la unidad = '+u['unitCode']
        fields = [u['siiu'],city]
    else:
        return
    record = json.dumps(fields,ensure_ascii=False)
    assign(c,ident,city,(SIIU,record,selector),record)


def assign(c,ident,city,doc,quote,stamp=None):
    mid = student.town(c,city)
    if not mid:
        return
    changed = c.execute("""UPDATE organizations SET municipality_id=?,updated_at=?
                           WHERE id=? AND municipality_id IS NULL""",(mid,student.now(),ident))
    if changed.rowcount:
        student.proof(c,'organization',ident,doc,'city',city,quote,fetched_at=stamp)


def locate(c,ident,doc,quote,stamp=None):
    row = c.execute("""SELECT o.name,u.name FROM organizations o JOIN universities u ON u.id=o.university_id
                       WHERE o.id=? AND o.municipality_id IS NULL""",(ident,)).fetchone()
    if not row or not (u:=universities().get(row[1])):
        return
    name = row[0]
    if doc[0].rstrip('/')=='https://ceet.org.es/socios' and quote.endswith(' '+u['name']):
        for row in centres().get(u['siiu'],[]):
            if quote.endswith(' '+row['unit']+' '+u['name']):
                return official(c,ident,u,row)
    if name in quote and u['siiu'] in ('A Coruña','València (Estudi General)'):
        mentioned(c,ident,doc[0],u['name'],name)
    if centre:=school(u,quote):
        official(c,ident,u,centre)
    elif city:=named_city(u,name,quote):
        assign(c,ident,city,doc,name,stamp)
    elif u.get('singleCity'):
        official(c,ident,u)


def scope(c,ident,university,label):
    u = universities().get(university)
    if u and (centre:=school(u,label)):
        official(c,ident,u,centre)


def setup(c):
    c.execute("""CREATE TABLE IF NOT EXISTS organization_campuses(
        organization_id TEXT PRIMARY KEY REFERENCES organizations ON DELETE CASCADE,
        cities TEXT NOT NULL)""")


def ie(c,ident,url,titles):
    """Solo cuentan las fichas admitidas. La falta de sufijo no prueba Madrid."""
    codes = {'SC':('Segovia',), 'MC':('Madrid',), 'MIX':('Madrid','Segovia')}
    places = set()
    for title in titles:
        suffix = title.split()[-1].upper()
        if suffix in codes:
            places.update(codes[suffix])
            student.proof(c,'organization',ident,(url,title,None),'campus',codes[suffix],title)
    # No arrastrar una ciudad anterior del propio índice si cambia la ficha.
    c.execute('DELETE FROM organization_campuses WHERE organization_id=?',(ident,))
    c.execute("""UPDATE organizations SET municipality_id=NULL WHERE id=? AND source_url=?
        AND EXISTS (SELECT 1 FROM evidence WHERE organization_id=? AND field_path='city' AND source_url=?)
        AND NOT EXISTS (SELECT 1 FROM evidence WHERE organization_id=? AND field_path='city' AND source_url<>?)""",
        (ident,url,ident,url,ident,url))
    if len(places)>1:
        c.execute('INSERT INTO organization_campuses VALUES(?,?)',(ident,json.dumps(sorted(places))))
    elif places:
        title=next(t for t in titles if t.split()[-1].upper() in codes)
        assign(c,ident,places.pop(),(url,title,None),title)


def published(c,municipality_id,university):
    """La aproximación solo existe en el resultado público y no entra en identidad."""
    basis = 'evidence'
    if not municipality_id:
        u = universities().get(university)
        if not u:
            return {}
        municipality_id = student.town(c,u.get('mainCity'))
        basis = 'university'
    geo = c.execute('SELECT name,region,province FROM municipalities WHERE id=?',(municipality_id,)).fetchone()
    if geo:
        return dict(city=geo['name'],region=geo['region'],province=geo['province'],cityBasis=basis)
    return {}


def declared(c,ident,name,url):
    """La ficha de la USC declara un domicilio. Conservar únicamente el municipio."""
    doc = student.read({'url':url})
    if isinstance(doc,Exception):
        student.hold(c,'organization',url,'channel_unavailable',{'organization':ident,'error':type(doc).__name__})
        return
    final,_,soup = doc
    if final!=url or not soup.h1 or student.plain(soup.h1)!=name:
        return
    # El contenido dentro de <template> no forma parte de stripped_strings.
    addresses = []
    for field in soup.find_all('strong'):
        if not field.find_parent('usc-tabs-body-item') or field.parent.name!='p':
            continue
        label = ''.join(field.find_all(string=True)).strip()
        if re.fullmatch(r'Enderezo\s*:?',label):
            addresses.append(' '.join(' '.join(field.parent.find_all(string=True)).split()).rstrip('.'))
    if len(addresses)!=1:
        return
    # Probar primero el topónimo completo («Santiago de Compostela»).
    words = addresses[0].split()
    for size in range(min(len(words),7),0,-1):
        city = ' '.join(words[-size:])
        if student.town(c,city):
            assign(c,ident,city,(url,city,'usc-tabs-body-item p > strong: Enderezo (municipio)'),city)
            return


def postal(c,ident,university,url,address):
    """Solo el bloque address de la propia ficha, sin teléfonos ni correo."""
    u=universities().get(university)
    if not u:return
    places=[u['mainCity'],*u.get('otherCampuses',[])]
    hits=[(city,m[0]) for city in places if (m:=re.search(r'\b\d{5} '+re.escape(city)+r'\b',address))]
    if len(hits)==1:
        city,quote=hits[0]
        assign(c,ident,city,(url,quote,None),quote)


def faculties(c,ident,url,university,labels):
    u=universities().get(university)
    if not u:return
    rows=[school(u,label) for label in labels]
    # El directorio UCM antiguo aplicaba Madrid a todas las filas, incluso Somosaguas.
    # Solo retirar ese valor heredado del propio índice si carece de prueba.
    c.execute("""UPDATE organizations SET municipality_id=NULL
        WHERE id=? AND source_url=? AND municipality_id=?
        AND NOT EXISTS (SELECT 1 FROM evidence WHERE organization_id=? AND field_path='city')""",
        (ident,url,student.town(c,u['mainCity']),ident))
    if all(rows) and len({row['city'] for row in rows})==1:
        official(c,ident,u,min(rows,key=lambda r:r['code']))


def mentioned(c,ident,url,university,text):
    """Nombre o descripción de una sola tarjeta. Una mención a otro centro invalida el cruce."""
    u=universities().get(university)
    if not u:return
    tags=list(re.finditer(r'\b(?:facultad[e]?|facultat|escuela|escola)\b',text,re.I))
    if len(tags)==1:
        tail=text[tags[0].start():]
        for row in centres().get(u['siiu'],[]):
            for label in (row['unit'],row.get('label')):
                if not label or not re.match(re.escape(label)+r'(?=$|[.,:;() ])',tail,re.I):continue
                quote=tail[:len(label)]
                if not re.match(r'^(?:$|[.,:;()]| \(| (?:de la UB|de la Universitat de Barcelona|de la UDC|Universidad de Sevilla)\b)',tail[len(label):]):
                    continue
                student.proof(c,'organization',ident,(url,quote,None),'centre',label,quote)
                return official(c,ident,u,row)
    if university=='Universidad de León' and (quote:='Campus de Ponferrada') in text:
        assign(c,ident,'Ponferrada',(url,quote,None),quote)


UV_CENTRES='https://www.uv.es/uvweb/universidad/es/universitat/estructura-organizativa/centros-1285853459027.html'
UV_CAMPUS={
    'Blasco Ibáñez':'Campus de Blasco Ibáñez C/ Gascó Oliag, 3 46010 Valencia',
    'Els Tarongers':'Campus dels Tarongers Avda. dels Tarongers, s/n 46022 Valencia',
}


def detail(c,ident,name,url,layout):
    host=estilos.host(url)
    final,_,soup=student.document(url,volatile=True,allow=lambda u:estilos.host(u)==host)
    if layout=='uv':
        title=soup.select_one('#menu-cuatro-nivel h2.titulo-alternatiu')
        if final!=url or not title or student.plain(title)!=name:return
        fields=[student.plain(t) for t in soup.select('.info-convocatoria-inves > span.info2-convocatoria-inves')
                if t.find_previous_sibling('span') and student.plain(t.find_previous_sibling('span'))==
                'Campus de la UV con presencia de la organización']
        if len(fields)!=1 or fields[0] not in UV_CAMPUS:return
        campus=fields[0]
        student.proof(c,'organization',ident,(url,campus,None),'campus',campus,campus)
        quote=UV_CAMPUS[campus]
        assign(c,ident,'València',(UV_CENTRES,quote,None),quote)
    elif layout=='uma':
        if (not final.startswith('https://www.uma.es/asociaciones-de-estudiantes/info/')
                or not soup.h1 or estilos.norm(student.plain(soup.h1))!=estilos.norm(name)):return
        fields=[student.plain(t) for t in soup.select('p') if t.find_previous('h1') is soup.h1
                and not t.find_parent(['aside','footer','nav','template']) and
                re.match(r'^Dirección\s*:',student.plain(t),re.I)]
        if len(fields)!=1:return
        hit=re.search(r'\b(?:29\d{3} Málaga|Málaga, 29\d{3})\.?$',fields[0],re.I)
        if hit:assign(c,ident,'Málaga',(final,hit[0],None),hit[0])


def details(c,src,doc):
    """Turno de cuatro fichas pendientes. No almacenar direcciones ni contactos."""
    import directorio,operacion
    layout=src['locations']
    base=src['url']
    if doc[0]!=base:return
    missing=dict(c.execute("""SELECT name,id FROM organizations WHERE source_url=? AND
        status='active' AND municipality_id IS NULL""",(base,)))
    items=set()
    selector=('.listado-fi li.item-menu-nivel-2 .title a[title][href]' if layout=='uv'
              else src['selector'])
    for a in doc[2].select(selector):
        name=student.plain(a)
        if name not in missing or a.find_parent(['nav','aside','footer','template']):continue
        url=directorio.target(a,base)
        if not url or estilos.host(url)!=estilos.host(base):continue
        if layout=='uv':
            if a['title']!=name or not url.startswith('https://www.uv.es'+src['path']):continue
        elif not url.startswith(('https://www.uma.es/asociaciones-de-estudiantes/info/',
                                 'https://www.uma.es/cms/base/redireccion_publica/base/basecontent/')):continue
        items.add((url,name))
    key='sedes:'+base
    cursor=operacion.get(c,key).get('last','')
    for url,name in sorted(items,key=lambda row:(row[0]<=cursor,row))[:4]:
        operacion.store(c,key,{'last':url})
        try:detail(c,missing[name],name,url,layout)
        except (ValueError,OSError,subprocess.SubprocessError) as exc:
            if str(exc) in ('HTTP 403','HTTP 429','robots','robots sin confirmar'):break
