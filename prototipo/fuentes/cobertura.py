"""Qué universidades se vigilan y cuáles se han quedado a oscuras. Solo lee."""
from collections import Counter, defaultdict
from datetime import datetime
from pathlib import Path
import json
import sys

import estilos
import student

CENSUS = Path(__file__).with_name('universidades.json')
# Vía → grupo de la configuración. Una universidad está cubierta con las tres.
GROUPS = {'asociaciones': ('directories',), 'agenda': ('agendas', 'agregadores'), 'noticias': ('noticias',)}
# Una vía cuenta como viva si alguna de sus páginas se leyó en este plazo.
FRESH = 14


def census():
    return json.loads(CENSUS.read_text(encoding='utf-8'))


def owner(url, domains):
    try:host = estilos.host(url)
    except ValueError:return None
    parts = host.split('.')
    for i in range(len(parts)-1):
        if found := domains.get('.'.join(parts[i:])):return found


def report(c, config, stamp):
    """Fila por universidad con fuentes configuradas, última lectura y fichas activas."""
    rows = census()
    domains = {d: r['name'] for r in rows for d in r['domains']}
    names = {estilos.norm(n): r['name'] for r in rows for n in (r['name'], *r.get('aliases', []))}
    sources = defaultdict(Counter)
    for via, groups in GROUPS.items():
        for group in groups:
            for src in config.get(group, []):
                university = names.get(estilos.norm(src.get('university') or '')) or owner(src['url'], domains)
                if university:sources[university][via] += 1
    # Las tres colas guardan sus lecturas en tablas distintas. Un error no es una lectura.
    tables = {r[0] for r in c.execute("SELECT name FROM sqlite_master WHERE type='table'")}
    last = defaultdict(dict)
    # Una ficha antigua que siga en cola no puede mantener viva una agenda caída.
    agendas = {s['url'] for group in GROUPS['agenda'] for s in config.get(group, [])}
    failed = defaultdict(list)
    if 'aggregate_pages' in tables:
        for url, in c.execute("SELECT url FROM aggregate_pages WHERE result='failed'"):
            if url in agendas and (university := owner(url, domains)):failed[university].append(url)
    for via, table, query in [
            ('asociaciones', 'monitored', "SELECT url,last_ok FROM monitored WHERE kind NOT LIKE 'aggregate_%'"),
            ('agenda', 'aggregate_pages', "SELECT url,last_read FROM aggregate_pages WHERE result='index'"),
            ('noticias', 'news_pages', "SELECT url,last_read FROM news_pages WHERE result!='failed'")]:
        if table not in tables:continue
        for url, day in c.execute(query):
            if via=='agenda' and url not in agendas:continue
            if day and (university := owner(url, domains)):
                last[university][via] = max(day, last[university].get(via, ''))
    # Un directorio puede estar en un dominio ajeno a la universidad.
    for src in config.get('directories', []):
        university = names.get(estilos.norm(src.get('university') or ''))
        row = university and c.execute('SELECT max(last_ok) FROM monitored WHERE url=?', (src['url'],)).fetchone()
        if row and row[0]:last[university]['asociaciones'] = max(row[0], last[university].get('asociaciones', ''))
    groups = Counter()
    for name, n in c.execute("""SELECT u.name,count(*) FROM organizations o JOIN universities u ON u.id=o.university_id
            WHERE o.status='active' GROUP BY u.id"""):
        groups[names.get(estilos.norm(name))] += n
    result = []
    for r in rows:
        row = dict(universidad=r['name'], tipo=r['type'], zona=r['zone'], colectivos=groups[r['name']])
        for via in GROUPS:
            day = last[r['name']].get(via)
            fresh = bool(day) and (stamp-datetime.fromisoformat(day)).days < FRESH
            count = sources[r['name']][via]
            row[via] = 'falta' if not count else 'viva' if fresh else 'parada' if day else 'sin leer'
        if failures:=failed.get(r['name']):
            row['avisosAgenda'] = sorted(failures)
            if row['agenda']=='sin leer':row['agenda']='parada'
        result.append(row)
    return result


def summary(rows):
    return {kind: {'total': sum(r['tipo']==kind for r in rows),
                   **{via: sum(r['tipo']==kind and r[via]=='viva' for r in rows) for via in GROUPS},
                   'completas': sum(r['tipo']==kind and all(r[v]=='viva' for v in GROUPS) for r in rows),
                   'aOscuras': sum(r['tipo']==kind and not any(r[v]=='viva' for v in GROUPS) for r in rows)}
            for kind in ('publica', 'privada')}


if __name__ == '__main__':
    import sqlite3
    path = Path(sys.argv[1]) if len(sys.argv)>1 else Path(__file__).resolve().parents[2]/'datos/agenda.sqlite3'
    rows = report(sqlite3.connect(f'file:{path}?mode=ro', uri=True), student.load(), datetime.fromisoformat(student.now()))
    for r in rows:
        print(f"{r['zona']:7}{r['tipo']:8}{r['universidad'][:46]:47}{r['colectivos']:4}  "+
              '  '.join(f'{v} {r[v]:9}' for v in GROUPS))
        for url in r.get('avisosAgenda',[]):print('  Agenda sin lectura válida · '+url)
    print(json.dumps(summary(rows), ensure_ascii=False, indent=1))
