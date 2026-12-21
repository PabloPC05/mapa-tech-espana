"""Actualización de la instantánea local. Combina fuentes públicas y descubrimiento independiente."""
import datetime as dt
import descubrir, estilos
import json
import re
import seguimiento as tracker
import sys
import unicodedata
from pathlib import Path
from urllib.parse import urlsplit

base = Path(__file__).resolve().parent
today = dt.date.today()
cities = json.loads((base/'ciudades.json').read_text())
def norm(s):
    return ''.join(c for c in unicodedata.normalize('NFKD',s.lower()) if c.isalnum())
def category(name):
    for word,label in [('hackathon','Hackathons'),('workshop','Talleres'),('bootcamp','Talleres'),('talks','Charlas'),('meetup','Meetups')]:
        if word in name.lower():
            return label
    return 'Conferencias'

c=tracker.db()
tracker.seed(c)
tracker.publish(c)
c.commit()
if '--seed' in sys.argv:sys.exit(0)
tracker.poll(c)
tracker.publish(c)
c.commit()
if '--tick' in sys.argv and not tracker.due_full(c):sys.exit(0)
events = {}
for page in range(1,6):
    url = 'https://dev.events/EU/ES' + (f'?page={page}' if page>1 else '')
    try:html=estilos.fetch(url)[0]
    except Exception as exc:
        print('No disponible',url,type(exc).__name__)
        break
    for raw in re.findall(r'<script[^>]*ld\+json[^>]*>(.*?)</script>', html, re.S | re.I):
        try:
            items = list(descubrir.events(json.loads(raw)))
        except (ValueError, TypeError):
            continue
        for data in items:
            try:
                if str(data.get('eventStatus') or 'EventScheduled').rsplit('/', 1)[-1] not in (
                    'EventScheduled', 'EventRescheduled'
                ):
                    continue
                city, _ = descubrir.event_place(data)
                start, end = descubrir.dated(data)
                name = data['name'].strip()
                target = descubrir.public_url(data.get('url'), url)
                if not city or end < today or end < start or not target or urlsplit(target).hostname != 'dev.events':
                    continue
                key = norm(re.sub(r'\b20\d\d\b', '', name)) + str(start.year) + norm(city)
                if key in events:
                    if events[key]['start'] != str(start):
                        print('Revisar fechas:', name, start, events[key]['start'])
                        events[key]['conflict'] = True
                    continue
                event = dict(id=key, name=name, type=category(name), city=city, coords=cities[city],
                             url=target, start=str(start), end=str(end))
                event.update(descubrir.fields(data,target))
                events[key] = event
            except (TypeError, ValueError, KeyError, AttributeError):
                continue
    if 'moreButton' not in html:
        break
for item in descubrir.run():
    year=(item['start'] or 'pendiente')[:4]
    key=norm(re.sub(r'\b20\d\d\b','',item['name']))+year+norm(item['city'])
    if key in events:
        if events[key]['start'] != item['start']:
            print('Revisar fechas:',item['name'])
            events[key]['conflict']=True
        continue
    events[key]=dict(id=key,**item)
if events:
    tracker.merge(c,events)
    tracker.publish(c)
    c.commit()
else:
    print('Sin registros nuevos. Se mantiene la instantánea.')
estilos.update()
import marcas
marcas.update()
