"""Qué universidades se vigilan y cuáles se han quedado a oscuras. Solo lee."""
from collections import Counter, defaultdict
from datetime import datetime
from pathlib import Path
import json
import sys
from functools import lru_cache
import turnos

import estilos
import student

CENSUS = Path(__file__).with_name('universidades.json')
# Vía → grupo de la configuración. Una universidad está cubierta con las tres.
GROUPS = {'asociaciones': ('directories',), 'agenda': ('agendas', 'agregadores'), 'noticias': ('noticias',)}


def census():
    return json.loads(CENSUS.read_text(encoding='utf-8'))


def owner(url, domains):
    try:host = estilos.host(url)
    except ValueError:return None
    parts = host.split('.')
    for i in range(len(parts)-1):
        if found := domains.get('.'.join(parts[i:])):return found


@lru_cache(maxsize=1)
def lookup():
    rows = census()
    return ({d:r['name'] for r in rows for d in r['domains']},
            {estilos.norm(n):r['name'] for r in rows for n in (r['name'],*r.get('aliases',[]))})


def institution(name, url):
    domains,names = lookup()
    return names.get(estilos.norm(name or '')) or owner(url,domains)


def report(c, config, stamp):
    """Medir cada índice por separado. Una ficha reciente no rejuvenece su índice."""
    tables = {r[0] for r in c.execute("SELECT name FROM sqlite_master WHERE type='table'")}
    _,names = lookup()
    states = {}
    if 'source_state' in tables:
        states = {(v,u):(ok,productive,empty) for v,u,ok,productive,empty in c.execute(
            'SELECT via,url,last_ok,productive,empty FROM source_state')}
    sites = defaultdict(dict)
    def add(via,url,day=None,name=None):
        university = institution(name,url)
        if not university:return
        success,productive,empty = states.get((via,url),(day,day,0))
        sites[university,via][url] = success,productive,empty

    monitored = {(u,k):ok for u,k,ok in c.execute('SELECT url,kind,last_ok FROM monitored')}
    for src in config.get('directories',[]):
        url = src['url']
        add('asociaciones',url,monitored.get((url,src.get('adapter','directory'))),src.get('university'))
    for src in [*config.get('agendas',[]),*config.get('agregadores',[])]:
        url = src['url'].format(season=stamp.year+int(stamp.month>=7))
        add('agenda',url,monitored.get((url,'aggregate_'+src['adapter'])),src.get('university'))

    for src in config.get('noticias',[]):
        add('portadas',src['url'],name=src.get('university'))
        for url in src.get('channels',{}).values():
            add('noticias',url,name=src.get('university'))
    # El aviso permanece aunque la universidad conserve otra agenda válida.
    failed = defaultdict(list)
    if 'aggregate_pages' in tables:
        for url, in c.execute("SELECT url FROM aggregate_pages WHERE result='failed' ORDER BY url"):
            for (university,via),observed in sites.items():
                if via=='agenda' and url in observed:failed[university].append(url)
    legacy = False
    if 'news_pages' in tables:
        legacy = 'kind' not in {r[1] for r in c.execute('PRAGMA table_info(news_pages)')}
        if legacy:
            for url,day in c.execute("SELECT url,last_read FROM news_pages WHERE result='index'"):
                add('noticias',url,day)
        else:
            for url,kind,day,result in c.execute("""SELECT url,kind,last_read,result FROM news_pages
                    WHERE kind NOT IN ('article','series','archive')"""):
                add('portadas' if kind=='home' else 'noticias',url,day if result=='index' else None)
    if 'organization_channels' in tables:
        for url,day,name,adapter in c.execute("""SELECT ch.url,ch.last_ok,u.name,ch.adapter FROM organization_channels ch
                JOIN organizations o ON o.id=ch.organization_id LEFT JOIN universities u ON u.id=o.university_id
                WHERE o.status='active' AND ch.enabled AND ch.verified_at IS NOT NULL
                AND ch.kind NOT IN ('instagram','github','eventbrite')"""):
            add('portadas' if adapter=='campus_portal' else 'canales',url,day,name)
    if 'events' in tables:
        for url,day,name in c.execute("""SELECT e.source_url,e.verified_at,u.name FROM events e
                LEFT JOIN organizations o ON o.id=e.organization_id LEFT JOIN universities u ON u.id=o.university_id
                WHERE e.status='active' AND e.source_url IS NOT NULL"""):
            # Para una ficha importa la prueba, no el último 200 de la web.
            if university := institution(name,url):
                sites[university,'convocatorias'][url] = day,day,0
    groups = Counter()
    for name,n in c.execute("""SELECT u.name,count(*) FROM organizations o JOIN universities u ON u.id=o.university_id
            WHERE o.status='active' GROUP BY u.id"""):
        groups[names.get(estilos.norm(name))] += n
    result = []
    for r in census():
        name = r['name']
        row = dict(universidad=name,tipo=r['type'],zona=r['zone'],colectivos=groups[name],frescura={})
        for via,hours in turnos.GOALS.items():
            observations = sites[name,via]
            ages = [(stamp-datetime.fromisoformat(day)).total_seconds()/3600
                    for day,_,_ in observations.values() if day]
            current = [age for age in ages if age>=0]
            empty = sum(n>=3 for _,_,n in observations.values())
            stale = sum(age>hours for age in current)
            missing = len(observations)-len(current)
            row['frescura'][via] = dict(objetivoHoras=hours,fuentes=len(observations),
                horasMax=round(max(current),2) if current else None,
                horasMin=round(min(current),2) if current else None,
                sinLeer=missing,atrasadas=stale,sinResultados=empty)
            if not observations:state = 'falta'
            elif not current:state = 'sin leer'
            elif legacy and via=='noticias':state = 'viva' if min(current)<14*24 else 'parada'
            elif stale:state = 'parada'
            elif missing:state = 'parcial'
            elif via in GROUPS and not any(p and n<3 for _,p,n in observations.values()):state = 'vacía'
            else:state = 'viva'
            if via=='noticias' and not observations and sites[name,'portadas']:state = 'sin leer' if legacy else 'sin índice'
            row[via] = state
        if failed.get(name):
            row['avisosAgenda'] = failed[name]
            if row['agenda']=='sin leer':row['agenda'] = 'parada'
        result.append(row)
    return result


def incidents(rows,stamp,previous):
    unread = {}
    groups = defaultdict(list)
    for row in rows:
        for via,info in row['frescura'].items():
            overdue = False
            if info['sinLeer']:
                key = via+' '+row['universidad']
                since = min(stamp,datetime.fromisoformat(previous.get(key,stamp.isoformat())))
                unread[key] = since.isoformat()
                overdue = (stamp-since).total_seconds()>info['objetivoHoras']*3600
            if overdue or info['atrasadas']:groups[via+' fuera de plazo'].append(row['universidad'])
            if info['sinResultados']:groups[via+' sin resultados'].append(row['universidad'])
    return dict(groups),unread


def summary(rows):
    return {kind: {'total': sum(r['tipo']==kind for r in rows),
                   **{via: sum(r['tipo']==kind and r[via]=='viva' for r in rows) for via in GROUPS},
                   'completas': sum(r['tipo']==kind and all(r[v]=='viva' for v in GROUPS) for r in rows),
                   'aOscuras': sum(r['tipo']==kind and not any(r[v]=='viva' for v in GROUPS) for r in rows)}
            for kind in ('publica', 'privada')}


if __name__ == '__main__':
    import sqlite3
    path = Path(sys.argv[1]) if len(sys.argv)>1 else Path(__file__).resolve().parents[2]/'datos/agenda.sqlite3'
    from contextlib import closing
    with closing(sqlite3.connect(f'file:{path}?mode=ro', uri=True)) as c:
        rows = report(c,student.load(),datetime.fromisoformat(student.now()))
    for r in rows:
        cells = []
        for via,info in r['frescura'].items():
            age = info['horasMax']
            label = r[via]+(f' {age:g} h' if age is not None else '')
            if info['sinResultados']:label += f" ({info['sinResultados']} sin resultados)"
            cells.append(via+' '+label)
        print(f"{r['zona']:7}{r['tipo']:8}{r['universidad'][:46]:47}{r['colectivos']:4}  "+'  '.join(cells))
        for url in r.get('avisosAgenda',[]):print('  Agenda sin lectura válida · '+url)
    print(json.dumps(summary(rows), ensure_ascii=False, indent=1))
