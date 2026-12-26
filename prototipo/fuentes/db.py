"""Conexiones, migración transaccional y copias consistentes del catálogo."""
import json
from pathlib import Path
import sqlite3

VERSION = 2
ROOT = Path(__file__).parent


def check(c):
    if c.execute('PRAGMA integrity_check').fetchall()[0][0] != 'ok' or c.execute('PRAGMA foreign_key_check').fetchone():
        raise ValueError('Integridad de SQLite incorrecta')


def backup(source, destination):
    destination = Path(destination)
    destination.touch(mode=0o600, exist_ok=False)
    copy = sqlite3.connect(destination)
    try:
        # sqlite3_backup_step reintenta BUSY indefinidamente incluso con
        # busy_timeout. El temporizador vuelve a intentarlo en el próximo tick.
        def progress(status, remaining, total):
            if status in (5, 6):  # SQLITE_BUSY, SQLITE_LOCKED en Python 3.10
                raise sqlite3.OperationalError('Base ocupada durante la copia')
        source.backup(copy, progress=progress)
        check(copy)
    finally:
        copy.close()


def guards(table, column):
    # Primero se crea el borrador, luego la evidencia y, al final, se permite activarlo.
    return f"""
    CREATE TRIGGER {table}_draft BEFORE INSERT ON {table} WHEN NEW.status='active'
    BEGIN SELECT RAISE(ABORT,'Falta evidencia'); END;
    CREATE TRIGGER {table}_verify AFTER UPDATE ON {table}
    WHEN NEW.status='active' AND (NEW.checked_at IS NULL OR NEW.verified_at IS NULL
        OR NEW.source_url NOT LIKE 'https://%' OR NOT EXISTS(
        SELECT 1 FROM evidence WHERE {column}=NEW.id AND field_path='eligibility'
        AND source_url LIKE 'https://%'))
    BEGIN SELECT RAISE(ABORT,'Falta verificar la elegibilidad'); END;
    CREATE TRIGGER {table}_keep_proof BEFORE DELETE ON evidence
    WHEN EXISTS(SELECT 1 FROM {table} WHERE id=OLD.{column} AND status='active')
    BEGIN SELECT RAISE(ABORT,'Evidencia activa'); END;
    """


def reference_data(c):
    from territorio import REGION
    towns=json.loads((ROOT/'municipios.json').read_text())
    c.executemany("INSERT INTO municipalities VALUES(?,?,?,?,?,?)",
        ((code,name,province,REGION[province],lon,lat) for province,rows in towns.items()
         for name,code,lat,lon in rows))
    from estilos import norm
    for city,venues in json.loads((ROOT/'venues.json').read_text()).items():
        ids=c.execute('SELECT id FROM municipalities WHERE name=?',(city,)).fetchall()
        if len(ids)!=1:
            continue
        for venue in venues:
            key=ids[0][0]+'-'+norm(venue['venue'])+'-'+norm(venue['address'])
            c.execute('''INSERT INTO venues(id,municipality_id,name,normalized_name,address,longitude,latitude,source_url)
                VALUES(?,?,?,?,?,?,?,?)''',(key,ids[0][0],venue['venue'],norm(venue['venue']),venue['address'],
                    *venue['point'],venue['venueSource']))
    for path in sorted(ROOT.glob('sedes-*.json')):
        for identifier,details in json.loads(path.read_text()).items():
            c.execute("INSERT OR IGNORE INTO legacy_venues VALUES(?,?,?,?)",
                      (identifier,details['start'],path.name,json.dumps(details)))
    c.execute("""UPDATE events SET municipality_id=(
        SELECT min(id) FROM municipalities WHERE name=json_extract(events.payload,'$.city')
        HAVING count(*)=1)""")


def migrate(c):
    version = c.execute('PRAGMA user_version').fetchone()[0]
    if version == VERSION:
        return
    if version != 0:
        raise ValueError(f'Versión SQLite desconocida: {version}')
    legacy = (ROOT/'legacy.sql').read_text()
    schema = (ROOT/'schema.sql').read_text()
    triggers = ''.join(guards(*pair) for pair in (
        ('organizations','organization_id'), ('events','event_id'), ('startups','startup_id')))
    # executescript hace un commit implícito antes del script. BEGIN debe ir dentro.
    try:
        view = legacy[legacy.index('CREATE VIEW'):legacy.index('CREATE TABLE IF NOT EXISTS history')]
        c.executescript('BEGIN IMMEDIATE;\n'+legacy+schema+view+triggers)
        reference_data(c)
        check(c)
        c.execute(f'PRAGMA user_version={VERSION}')
        c.commit()
    except Exception:
        c.rollback()
        raise


def connect(path):
    if str(path) != ':memory:':
        Path(path).parent.mkdir(exist_ok=True,parents=True)
    c = sqlite3.connect(path,timeout=20)
    c.row_factory = sqlite3.Row
    try:
        c.execute('PRAGMA foreign_keys=ON')
        if str(path)!=':memory:' and not c.execute('PRAGMA user_version').fetchone()[0] and c.execute(
                "SELECT 1 FROM sqlite_master WHERE name='events'").fetchone():
            from uuid import uuid4
            backup(c,Path(path).with_name(f'{Path(path).stem}-v0-{uuid4().hex[:12]}.sqlite3'))
        migrate(c)
        return c
    except Exception:
        c.close()
        raise


def quarantine(c, identifier, item, reason):
    payload = json.dumps(item,ensure_ascii=False,sort_keys=True)
    if not c.execute("""SELECT 1 FROM revisions WHERE event_id=? AND reason=?
            AND payload=? AND status='quarantine'""",(identifier,reason,payload)).fetchone():
        c.execute("""INSERT INTO revisions(event_id,status,reason,actor,payload)
            VALUES(?,'quarantine',?,'ingest',?)""",(identifier,reason,payload))
