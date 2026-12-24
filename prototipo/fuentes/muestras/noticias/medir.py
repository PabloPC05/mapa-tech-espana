"""Evalúa copias completas por SHA-256 sin red, sin escribir la base ni usar etiquetas como entrada."""
from argparse import ArgumentParser
from datetime import date
from hashlib import sha256
from pathlib import Path
from unittest.mock import patch
import json
import sqlite3
import sys

from bs4 import BeautifulSoup

HERE = Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parents[1]))
import agregadores
import descubrir
import noticias
import release
import seguimiento
import student


def extract(c,url,raw,own):
    def page():
        return BeautifulSoup(raw.decode('utf-8','replace'),'html.parser')

    soup = page()
    # Ensayo de extracción de la página en su fecha editorial, sin atribuir
    # disponibilidad histórica a fichas sin fecha. Los cortes los mide ciego_not.
    day = noticias.published(soup) or '2025-01-01'
    with (patch.object(descubrir,'today',return_value=date.fromisoformat(day)),
          patch.object(student,'now',return_value=day+'T12:00:00+00:00'),
          patch.object(seguimiento,'today',return_value=day)):
        if own:
            result = agregadores.ingest(c,(url,student.plain(soup),soup))
            if result=='verified':return
            soup = page()
        noticias.enqueue(c,url,'article')
        row = dict(c.execute('SELECT * FROM news_pages WHERE url=?',(url,)).fetchone())
        noticias.process(c,row,(url,soup,[]),set())


def measure(c,rows,folder):
    student.setup(c)
    c.execute('DROP TABLE IF EXISTS news_pages')
    noticias.setup(c)
    c.execute("""UPDATE events SET status='archived',state='excluded',payload=json_set(payload,
              '$.url','https://example.org/'||id,'$.name','x','$.start','2000-01-01')""")
    hits = published = positives = located = 0
    for row in rows:
        digest = row['sha256']
        raw = (folder/digest).read_bytes()
        if sha256(raw).hexdigest()!=digest:raise ValueError('Ha cambiado '+row['url'])
        c.execute('SAVEPOINT page')
        extract(c,row['url'],raw,row['clase']=='propia')
        events = release.rows(c)['events']
        c.execute('ROLLBACK TO page')
        c.execute('RELEASE page')
        positives += row['publicable']
        published += len(events)
        if events:
            event, = events
            correct = (row['publicable'] and event['name']==row['titulo']
                       and event['start']==row['inicio'] and event['end']==row['fin']
                       and event['city'] in (None,row['municipio']))
            hits += correct
            located += correct and bool(event['city'])
            print('OK' if correct else 'ERROR',event['name'],event['start'],event['end'],
                  event['city'],event['eligibility'],row['url'])
        elif row['publicable']:print('OMISIÓN',row['url'])
    print(f'Aciertos {hits}, publicadas {published}, publicables {positives}, aciertos con municipio {located}')


if __name__=='__main__':
    parser = ArgumentParser(description=__doc__)
    parser.add_argument('muestra',choices=('desarrollo','reservado','p4'))
    parser.add_argument('capturas',type=Path)
    parser.add_argument('base',type=Path)
    args = parser.parse_args()
    records = [json.loads(line) for line in (HERE/(args.muestra+'.jsonl')).read_text().splitlines()]
    db = sqlite3.connect(':memory:')
    db.row_factory = sqlite3.Row
    sqlite3.connect(args.base.resolve().as_uri()+'?mode=ro',uri=True).backup(db)
    db.execute('PRAGMA foreign_keys=ON')
    measure(db,records,args.capturas)
